import logging
import os
import subprocess
import tempfile
from pathlib import Path

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.repository_conflict import RepositoryConflict

log = logging.getLogger(__name__)


class GitRepository:
    """The git commands the configuration repository needs, through the git CLI.

    Blocking: callers run these in a thread.
    """

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    @property
    def root(self) -> Path:
        return self._root

    def exists(self) -> bool:
        return (self._root / ".git").is_dir()

    def clone(
        self, url: str, env: dict[str, str], branch: str | None = None, shallow: bool = False
    ) -> None:
        self._root.parent.mkdir(parents=True, exist_ok=True)
        options = ["--branch", branch] if branch else []
        if shallow:
            options += ["--depth", "1"]
        result = subprocess.run(
            ["git", "clone", "--quiet", *options, "--", url, str(self._root)],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **env},
            timeout=300,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git clone failed: {result.stderr.strip()}")

    def init(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        self._git("init", "--quiet", "--initial-branch=main")

    def head(self) -> str | None:
        result = self._git("rev-parse", "--verify", "--quiet", "HEAD", check=False)
        return result.stdout.strip() or None

    def _born(self) -> bool:
        """Whether the checked-out branch has a commit, after taking the remote's
        when it has none (`adopt_remote_branch`)."""
        if self.head() is not None:
            return True
        self.adopt_remote_branch()
        return self.head() is not None

    def commit(self, paths: list[str], message: str, author: ChangeAuthor) -> str | None:
        """Commits exactly `paths` (added, changed or removed); None when nothing in
        them changed. Other edits in the working tree are left alone, except on a
        branch without any commit, where the first commit takes the whole tree
        (`_born`)."""
        if not self._born():
            return self.commit_all(message, author)
        self._git("add", "--all", "--", *paths)
        staged = self._git("diff", "--cached", "--quiet", "--", *paths, check=False)
        if staged.returncode == 0:
            return None
        identity = f"{author.name} <{author.email}>"
        self._git(
            "-c", f"user.name={author.name}", "-c", f"user.email={author.email}",
            "commit", "--quiet", f"--author={identity}", "-m", message, "--", *paths,
        )  # fmt: skip
        return self.head()

    def log(self, path: str, limit: int = 50) -> list[dict[str, str]]:
        """Newest first: commit, author, date (ISO) and subject."""
        result = self._git(
            "log", f"-{limit}", "--follow", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%s",
            "--", path, check=False,
        )  # fmt: skip
        entries = []
        for line in result.stdout.splitlines():
            commit, name, email, date, subject = line.split("\x1f")
            entries.append(
                {"commit": commit, "author": name, "email": email, "date": date, "subject": subject}
            )
        return entries

    def changes(
        self,
        limit: int,
        ref: str = "HEAD",
        path: str | None = None,
        skip: int = 0,
        exclude: list[str] | None = None,
    ) -> list[dict]:
        """The newest `limit` commits of `ref` (after skipping `skip`), newest first,
        each with the files it touched: commit, author, email, date, subject and
        `files`, a list of (status letter, path). With `path`, only the commits
        touching it; with `exclude`, only those none of those refs has."""
        result = self._git(
            "log", f"-{limit}", f"--skip={skip}", "--name-status", "--no-renames",
            "--format=%x1e%H%x1f%an%x1f%ae%x1f%aI%x1f%s", ref,
            *(["--not", *exclude] if exclude else []), "--", *([path] if path else []),
            check=False,
        )  # fmt: skip
        entries = []
        for block in result.stdout.split("\x1e")[1:]:
            head, *lines = block.splitlines()
            commit, name, email, date, subject = head.split("\x1f")
            files = []
            for line in lines:
                status, _, file = line.partition("\t")
                if file:
                    files.append((status[:1], file))
            entries.append(
                {"commit": commit, "author": name, "email": email, "date": date,
                 "subject": subject, "files": files}
            )  # fmt: skip
        return entries

    def resolve(self, ref: str) -> str | None:
        """The commit `ref` names (a branch or a commit id), or None."""
        if not ref or ref.startswith("-"):
            return None
        result = self._git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
        return result.stdout.strip() or None

    def tree(self, ref: str) -> list[dict]:
        """Every file in `ref`: path, blob id and size in bytes."""
        result = self._git("ls-tree", "-r", "--long", "-z", ref)
        files = []
        for entry in result.stdout.split("\0"):
            if not entry:
                continue
            meta, _, path = entry.partition("\t")
            _mode, kind, blob, size = meta.split()
            if kind == "blob":
                files.append({"path": path, "blob": blob, "size": int(size)})
        return files

    def blob(self, ref: str, path: str) -> str | None:
        """The blob id of `path` in `ref`; None when it is not there."""
        result = self._git("rev-parse", "--verify", "--quiet", f"{ref}:{path}", check=False)
        return result.stdout.strip() or None

    def commit_on(
        self, branch: str, files: dict[str, str | None], message: str, author: ChangeAuthor
    ) -> str | None:
        """Commits `files` (text, or None to remove) on `branch` in a temporary
        worktree, so the checked-out configuration is not touched. Returns the new
        commit, or None when nothing changed."""
        with tempfile.TemporaryDirectory(prefix="aios-edit-") as tmp:
            place = Path(tmp) / "tree"
            self._git("worktree", "add", "--quiet", str(place), branch)
            try:
                other = GitRepository(place)
                for path, text in files.items():
                    file = place / path
                    if text is None:
                        file.unlink(missing_ok=True)
                    else:
                        file.parent.mkdir(parents=True, exist_ok=True)
                        file.write_text(text, encoding="utf-8")
                return other.commit(list(files), message, author)
            finally:
                self._git("worktree", "remove", "--force", str(place), check=False)
                self._git("worktree", "prune", check=False)

    def show(self, commit: str, path: str) -> str | None:
        """The file as it was in `commit`; None when it did not exist there."""
        result = self._git("show", f"{commit}:{path}", check=False)
        return result.stdout if result.returncode == 0 else None

    def diff(self, commit: str, path: str) -> str:
        """What `commit` changed in `path`."""
        result = self._git("show", "--format=", commit, "--", path, check=False)
        return result.stdout

    def current_branch(self) -> str:
        """The checked-out branch, also before its first commit; `HEAD` when
        detached."""
        result = self._git("symbolic-ref", "--quiet", "--short", "HEAD", check=False)
        return result.stdout.strip() or "HEAD"

    def branches(self) -> list[dict[str, str]]:
        """Every branch with its newest commit, newest branch first."""
        result = self._git(
            "for-each-ref", "--sort=-committerdate",
            "--format=%(refname:short)%1f%(objectname)%1f%(authorname)%1f%(committerdate:iso-strict)%1f%(subject)",
            "refs/heads",
        )  # fmt: skip
        rows = []
        for line in result.stdout.splitlines():
            name, commit, author, date, subject = line.split("\x1f")
            rows.append(
                {"name": name, "commit": commit, "author": author, "date": date, "subject": subject}
            )
        return rows

    def ahead_behind(self, branch: str, base: str) -> tuple[int, int]:
        """Commits on `branch` that `base` lacks, and the other way round."""
        counts = self._git("rev-list", "--left-right", "--count", f"{branch}...{base}").stdout
        ahead, behind = counts.split()
        return int(ahead), int(behind)

    def is_clean(self) -> bool:
        return not self._git("status", "--porcelain").stdout.strip()

    def uncommitted(self) -> list[dict[str, str]]:
        """Edits in the working tree no commit holds: status letter and path, `?`
        for a file git does not track yet."""
        result = self._git("status", "--porcelain", "--untracked-files=all", "--no-renames")
        rows = []
        for line in result.stdout.splitlines():
            status = line[:2].strip()
            rows.append({"status": "?" if status == "??" else status[:1], "path": line[3:]})
        return rows

    def repair_index(self) -> list[str]:
        """Puts back git's index for the files it lost track of: staged as changed
        although the file on disk is just as HEAD has it. ai-os stages nothing
        outside a commit, so such an entry means the index was written from an
        older read (two processes on one repository); the console would list each
        file as deleted and as a new file at once. Only those entries are reset;
        no file on disk changes. Returns the paths put back."""
        if self.head() is None:
            return []
        staged = self._git("diff", "--cached", "--name-only", "--no-renames", "-z", "HEAD")
        paths = [p for p in staged.stdout.split("\0") if p]
        if not paths:
            return []
        committed = {}
        for entry in self._git("ls-tree", "-r", "-z", "HEAD", "--", *paths).stdout.split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                committed[path] = meta.split()[2]
        on_disk = [p for p in paths if (self._root / p).is_file()]
        hashed = self._git("hash-object", "--stdin-paths", input="\n".join(on_disk))
        disk = dict(zip(on_disk, hashed.stdout.split(), strict=True))
        broken = [p for p in paths if disk.get(p) == committed.get(p)]
        if broken:
            self._git("reset", "--quiet", "HEAD", "--", *broken, check=False)
        return broken

    def commit_all(self, message: str, author: ChangeAuthor) -> str | None:
        """Commits every edit in the working tree; None when there is none."""
        self._born()
        self._git("add", "--all")
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return None
        identity = f"{author.name} <{author.email}>"
        self._git(
            "-c", f"user.name={author.name}", "-c", f"user.email={author.email}",
            "commit", "--quiet", f"--author={identity}", "-m", message,
        )  # fmt: skip
        return self.head()

    def discard(self) -> None:
        """Throws away every edit in the working tree, untracked files too (ignored
        ones stay)."""
        self._git("reset", "--hard", "--quiet", "HEAD")
        self._git("clean", "-d", "--force", "--quiet")

    def reset_branch(self, name: str, target: str) -> None:
        """Points `name` at `target`'s commit. The checked-out branch takes the
        working tree along, so its uncommitted edits are gone too."""
        if name == self.current_branch():
            self._git("reset", "--hard", "--quiet", target)
            self._git("clean", "-d", "--force", "--quiet")
        else:
            self._git("branch", "--force", name, target)

    def create_branch(self, name: str, start: str) -> None:
        self._git("branch", name, start)

    def checkout(self, name: str) -> None:
        """Switches to `name`; a branch only the remote has is created from it.
        Should the switch leave the branch without a commit, it takes the remote's."""
        self._git("checkout", "--quiet", name)
        if not self._born():
            log.warning("the configuration is on %s, which has no commit yet", name)

    def adopt_remote_branch(self, name: str = "origin") -> str | None:
        """When the checked-out branch has no commit yet but the remote has that
        branch, points it at the remote's commit, as a checkout would have; the
        files on disk and the index stay as they are, so what differs from the
        remote shows as edits. Returns that commit, or None when there was nothing
        to do. A commit on such a branch would otherwise start a history of its own
        that the remote refuses, holding only the files of that one save."""
        if self.head() is not None:
            return None
        branch = self.current_branch()
        if branch == "HEAD":
            return None
        commit = self.resolve(f"refs/remotes/{name}/{branch}")
        if commit is None:
            return None
        # The empty old value: only while the branch still does not exist.
        self._git("update-ref", f"refs/heads/{branch}", commit, "", check=False)
        return commit if self.head() == commit else None

    def delete_branch(self, name: str, force: bool = False) -> None:
        self._git("branch", "-D" if force else "-d", name)

    def changed_files(self, branch: str, base: str) -> list[dict[str, str]]:
        """What `branch` changed since it left `base`: status letter and path."""
        result = self._git("diff", "--name-status", f"{base}...{branch}")
        rows = []
        for line in result.stdout.splitlines():
            status, _, path = line.partition("\t")
            rows.append({"status": status[:1], "path": path.split("\t")[-1]})
        return rows

    def merge(self, source: str, target: str, message: str, author: ChangeAuthor) -> list[str]:
        """Merges `source` into `target`; returns the conflicting files, or [] once
        merged. A conflict is aborted, never left half-done. A target that is not
        checked out is merged in a temporary worktree, so the running configuration
        is not touched."""
        if target == self.current_branch():
            return self._merge_in(self._root, source, message, author)
        with tempfile.TemporaryDirectory(prefix="aios-merge-") as tmp:
            place = Path(tmp) / "tree"
            self._git("worktree", "add", "--quiet", str(place), target)
            try:
                return self._merge_in(place, source, message, author)
            finally:
                self._git("worktree", "remove", "--force", str(place), check=False)
                self._git("worktree", "prune", check=False)

    def _merge_in(self, tree: Path, source: str, message: str, author: ChangeAuthor) -> list[str]:
        identity = ["-c", f"user.name={author.name}", "-c", f"user.email={author.email}"]
        result = subprocess.run(
            [
                "git",
                "-C",
                str(tree),
                *identity,
                "merge",
                "--no-ff",
                "--quiet",
                "-m",
                message,
                source,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return []
        conflicts = subprocess.run(
            ["git", "-C", str(tree), "diff", "--name-only", "--diff-filter=U"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
        subprocess.run(
            ["git", "-C", str(tree), "merge", "--abort"], capture_output=True, check=False
        )
        if not conflicts:
            raise RuntimeError(
                f"git merge failed: {result.stderr.strip() or result.stdout.strip()}"
            )
        return conflicts

    def is_ancestor(self, commit: str, ref: str) -> bool:
        """Whether `commit` is in the history of `ref` (or is it)."""
        result = self._git("merge-base", "--is-ancestor", commit, ref, check=False)
        return result.returncode == 0

    def revert(self, tip: str, commit: str, author: ChangeAuthor) -> str | None:
        """A new commit on top of `tip` that undoes what `commit` changed, made in a
        temporary worktree so no branch moves; None when there is nothing left to
        undo. Raises RepositoryConflict naming the files a later commit changed
        again."""
        parents = self._git("rev-list", "--parents", "-n", "1", commit).stdout.split()
        mainline = ["-m", "1"] if len(parents) > 2 else []
        identity = ["-c", f"user.name={author.name}", "-c", f"user.email={author.email}"]
        with tempfile.TemporaryDirectory(prefix="aios-revert-") as tmp:
            place = Path(tmp) / "tree"
            self._git("worktree", "add", "--quiet", "--detach", str(place), tip)
            try:
                other = GitRepository(place)
                result = other._git(
                    *identity, "revert", "--no-edit", *mainline, commit, check=False
                )
                if result.returncode == 0:
                    return other.head()
                conflicts = other._git("diff", "--name-only", "--diff-filter=U").stdout.split()
                other._git("revert", "--abort", check=False)
                if conflicts:
                    raise RepositoryConflict(
                        "later commits changed the same lines again in " + ", ".join(conflicts)
                    )
                if other.is_clean():
                    return None
                raise RuntimeError(f"git revert failed: {result.stderr.strip()}")
            finally:
                self._git("worktree", "remove", "--force", str(place), check=False)
                self._git("worktree", "prune", check=False)

    def restore(self, tip: str, commit: str, message: str, author: ChangeAuthor) -> str | None:
        """A new commit on top of `tip` whose files are exactly those of `commit`, so
        no branch moves and the history in between is kept; None when they already
        are."""
        tree = self._git("rev-parse", f"{commit}^{{tree}}").stdout.strip()
        if tree == self._git("rev-parse", f"{tip}^{{tree}}").stdout.strip():
            return None
        env = {
            "GIT_AUTHOR_NAME": author.name, "GIT_AUTHOR_EMAIL": author.email,
            "GIT_COMMITTER_NAME": author.name, "GIT_COMMITTER_EMAIL": author.email,
        }  # fmt: skip
        return self._git("commit-tree", tree, "-p", tip, "-m", message, env=env).stdout.strip()

    def advance(self, branch: str, old: str, new: str) -> None:
        """Moves `branch` from `old` to `new`, a commit on top of it. The checked-out
        branch is fast-forwarded, so its files follow."""
        if branch == self.current_branch():
            self._git("merge", "--ff-only", "--quiet", new)
        else:
            self._git("update-ref", f"refs/heads/{branch}", new, old)

    def remote_url(self, name: str = "origin") -> str | None:
        result = self._git("remote", "get-url", name, check=False)
        return result.stdout.strip() or None

    def set_remote(self, url: str, name: str = "origin") -> None:
        if self.remote_url(name) is None:
            self._git("remote", "add", name, url)
        else:
            self._git("remote", "set-url", name, url)

    def remove_remote(self, name: str = "origin") -> None:
        self._git("remote", "remove", name, check=False)

    def ls_remote(self, env: dict[str, str], name: str = "origin") -> str:
        """Raises with git's message when the remote cannot be reached or read."""
        return self._git("ls-remote", "--heads", name, env=env, timeout=60).stdout

    def fetch(self, env: dict[str, str], name: str = "origin") -> None:
        self._git("fetch", "--prune", name, env=env, timeout=120)

    def push(self, env: dict[str, str], branch: str | None, name: str = "origin") -> str:
        """Pushes one branch, or, when `branch` is None, every branch with commits
        the remote's copy lacks (as of the last fetch). A branch with nothing of
        its own is left out: a protected `main` that moves only by pull request on
        the server is behind there, and pushing it would only be refused. Raises
        naming each branch the remote refused, and what went through."""
        names = (
            [branch]
            if branch
            else [b["name"] for b in self.branches() if self.unpushed(b["name"], name) != []]
        )
        if not names:
            return ""
        refs = [f"refs/heads/{n}:refs/heads/{n}" for n in names]
        result = self._git("push", "--porcelain", name, *refs, env=env, timeout=120, check=False)
        if result.returncode == 0:
            return result.stdout
        refused, pushed = [], []
        for line in result.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) < 2 or line[:1] not in "*+-! =":
                continue
            ref = parts[1].split(":")[-1].removeprefix("refs/heads/")
            if line[0] == "!":
                refused.append(f"{ref} refused by the remote: {' '.join(parts[2:]).strip()}")
            elif line[0] != "=":
                pushed.append(ref)
        if not refused:
            raise RuntimeError(f"git push failed: {result.stderr.strip()}")
        prefix = f"pushed {', '.join(pushed)}; " if pushed else ""
        raise RuntimeError(prefix + "; ".join(refused))

    def unpushed(self, branch: str, name: str = "origin") -> list[str] | None:
        """The commits of `branch` the remote's lacks, newest first, as of the last
        fetch; None when the remote has no such branch (nothing of it is there)."""
        ref = f"refs/remotes/{name}/{branch}"
        if self._git("rev-parse", "--verify", "--quiet", ref, check=False).returncode != 0:
            return None
        return self._git("rev-list", f"{ref}..refs/heads/{branch}").stdout.split()

    def fetched_at(self) -> float | None:
        """When the remote was last fetched (or pushed to), as a timestamp."""
        stamps = [
            p.stat().st_mtime
            for p in [self._root / ".git" / "FETCH_HEAD", self._root / ".git" / "refs" / "remotes"]
            if p.exists()
        ]
        return max(stamps, default=None)

    def remote_ahead_behind(self, branch: str, name: str = "origin") -> tuple[int, int] | None:
        """Commits the local branch has that the remote's lacks, and the other way
        round, as of the last fetch; None when the remote has no such branch."""
        ref = f"refs/remotes/{name}/{branch}"
        if self._git("rev-parse", "--verify", "--quiet", ref, check=False).returncode != 0:
            return None
        return self.ahead_behind(branch, ref)

    def _git(
        self,
        *args: str,
        check: bool = True,
        env: dict[str, str] | None = None,
        timeout: float | None = None,
        input: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", "-C", str(self._root), *args],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **env} if env else None,
            timeout=timeout,
            input=input,
        )
        if check and result.returncode != 0:
            raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
        return result
