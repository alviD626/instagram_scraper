from pydantic import BaseModel


class InstagramUser(BaseModel):
    """
    Pydantic model for Instagram user data.
    """

    influencer_username: str
    infulner_adding_time: str
