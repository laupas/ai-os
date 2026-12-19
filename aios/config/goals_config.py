from pydantic import BaseModel, ConfigDict, Field


class GoalsConfig(BaseModel):
    model_config = ConfigDict(use_attribute_docstrings=True)

    recheck_days: float = Field(2, gt=0, le=60)
    """Days after a follow-up check of a waiting goal until the next one, as long as
    it keeps waiting. The first check is when what it waits for was expected."""
