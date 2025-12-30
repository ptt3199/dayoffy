from pydantic import BaseModel


class UserModel(BaseModel):
    slack_id: str
    full_name: str
    is_active: bool = True
    leave_balance: float = 0.0

    def to_dynamodb_item(self):
        from decimal import Decimal

        item = self.model_dump()
        # Convert floats to Decimal for DynamoDB
        if isinstance(item.get("leave_balance"), float):
            item["leave_balance"] = Decimal(str(item["leave_balance"]))
        return item
