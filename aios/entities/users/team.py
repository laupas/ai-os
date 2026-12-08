from pydantic import BaseModel


class Team(BaseModel):
    """People who work together and share things: memories, conversations, and the
    agents and connectors made available to the team. A team gives no rights; rights
    come only from groups. Stored in the configuration repository; who is in a team
    is kept on each user (`team_ids`). Only administrators manage teams."""

    id: str
    name: str
    description: str = ""
