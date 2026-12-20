import yaml

from aios.config_repo.current_author import AIOS
from aios.entities.users.group import Group
from aios.users.approval_rights_migration import ApprovalRightsMigration
from tests.config_repo.repo_world import RepoWorld


async def test_members_answer_their_own_and_administrators_keep_their_everyday_rights_once(
    tmp_path,
) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "groups").mkdir()
    (w.root / "groups" / "owner.yaml").write_text(
        "name: Owner\npermissions:\n- administer\n- chat\n- manage_people\n"
    )
    (w.root / "groups" / "member.yaml").write_text("name: Member\npermissions:\n- chat\n")
    (w.root / "groups" / "family.yaml").write_text("name: Family\npermissions:\n- chat\n")
    (w.root / "groups" / "leads.yaml").write_text("name: Leads\npermissions:\n- approve\n- chat\n")
    w.repo.commit(["groups"], "before", AIOS)
    groups = w._collection("groups", Group)  # type: ignore[attr-defined]
    await groups.load()

    await ApprovalRightsMigration(w.store, groups).run()
    await ApprovalRightsMigration(w.store, groups).run()

    member = yaml.safe_load((w.root / "groups" / "member.yaml").read_text())
    assert sorted(member["permissions"]) == ["approve_own", "chat"]
    owner = set(yaml.safe_load((w.root / "groups" / "owner.yaml").read_text())["permissions"])
    assert {"administer", "manage_agents", "manage_triggers", "view_logs", "approve"} <= owner
    assert "manage_connectors" not in owner and "manage_sync" not in owner
    leads = yaml.safe_load((w.root / "groups" / "leads.yaml").read_text())
    assert sorted(leads["permissions"]) == ["approve_own", "chat"]  # approve is guarded now
    family = yaml.safe_load((w.root / "groups" / "family.yaml").read_text())
    assert family["permissions"] == ["chat"]
    assert len(w.repo.log("groups/owner.yaml")) == 2  # "before" and one more
    assert w.repo.is_clean()
