# Database Design (DynamoDB)

## Table: `dayoffy_requests`

- **Partition Key (PK)**: `id` (UUID)
- **Sort Key (SK)**: None (Single Item Access)

## Global Secondary Indexes (GSI)

### `GSI_UserDate`

- **PK**: `created_by` (Slack User ID)
- **SK**: `start_date` (YYYY-MM-DD)
- **Purpose**: Efficiently query a user's request history and check for
  overlapping dates.

## Item Schema

```json
{
    "id": "UUID-V4",
    "ref_id": "OFF-1234",
    "created_by": "U123456",
    "manager_id": "U987654",
    "type": "leave",
    "status": "pending",
    "start_date": "2023-10-25",
    "end_date": "2023-10-26",
    "total_days": 2,
    "reason": "Vacation",
    "meta_data": {
        "leave_type": "full_day",
        "times": {}
    },
    "message_refs": {
        "employee_dm": {
            "ts": "1234.5678",
            "channel": "C123456"
        },
        "manager_dm": {
            "ts": "9876.5432",
            "channel": "C987654"
        },
        "channel": {
            "ts": "1111.2222",
            "channel": "C111111"
        }
    },
    "sync_status": "pending",
    "created_at": "2023-10-20T10:00:00Z",
    "updated_at": "2023-10-20T10:00:00Z"
}
```

## Query Patterns

1. **Get Request by ID**: `GetItem(PK=id)`
2. **Get User History**:
   `Query(Index=GSI_UserDate, PK=user_id, ScanIndexForward=False, Limit=5)`
3. **Check Overlap**:
   `Query(Index=GSI_UserDate, PK=user_id, SK between start and end)`
