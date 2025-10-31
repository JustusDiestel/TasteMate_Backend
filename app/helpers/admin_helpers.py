from pydantic import BaseModel


class BlockedUserInformation(BaseModel):
    deleted_user_id: int
    transferred_recipes: int
    banned_email: str
    to_user_id: int
