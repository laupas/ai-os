from aios.config_repo.skills_link import SkillsLink


async def test_the_link_points_at_the_repository_in_use(tmp_path) -> None:
    link = tmp_path / "app" / ".claude" / "skills"
    await SkillsLink(link, tmp_path / "config" / "skills").run()
    assert link.is_symlink() and link.resolve() == (tmp_path / "config" / "skills").resolve()


async def test_a_link_to_an_old_place_is_moved_to_the_new_one(tmp_path) -> None:
    link = tmp_path / "app" / ".claude" / "skills"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "data" / "config" / "skills")  # what the image ships
    await SkillsLink(link, tmp_path / "config" / "skills").run()
    assert link.resolve() == (tmp_path / "config" / "skills").resolve()


async def test_a_real_folder_there_is_left_alone(tmp_path) -> None:
    link = tmp_path / "app" / ".claude" / "skills"
    (link / "mine").mkdir(parents=True)
    await SkillsLink(link, tmp_path / "config" / "skills").run()
    assert not link.is_symlink() and (link / "mine").is_dir()
