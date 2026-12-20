"""DynamoDB single-table client wrapper with Decimal conversion, pagination, and optimistic locking."""

import base64
import json
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.core.exceptions import ConflictError, ExternalServiceError, ValidationError


def to_dynamodb_value(value: Any) -> Any:
    """Recursively convert floats to Decimal for boto3 DynamoDB compatibility."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_dynamodb_value(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [to_dynamodb_value(v) for v in value]
    return value


def from_dynamodb_value(value: Any) -> Any:
    """Recursively convert Decimal values back to int/float for Pydantic models."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: from_dynamodb_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_dynamodb_value(v) for v in value]
    return value


def encode_cursor(last_evaluated_key: dict[str, Any] | None) -> str | None:
    """Opaque URL-safe base64 cursor encoding for DynamoDB pagination keys."""
    if not last_evaluated_key:
        return None
    raw = json.dumps(from_dynamodb_value(last_evaluated_key), separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str | None) -> dict[str, Any] | None:
    """Decode an opaque pagination cursor back into an ExclusiveStartKey dict."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            return None
        return data
    except Exception:
        return None


def table_schema_definition(table_name: str = "SkillVaultTable") -> dict[str, Any]:
    """Canonical CreateTable schema definition matching infra/template.yaml."""
    return {
        "TableName": table_name,
        "BillingMode": "PAY_PER_REQUEST",
        "AttributeDefinitions": [
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
            {"AttributeName": "GSI1PK", "AttributeType": "S"},
            {"AttributeName": "GSI1SK", "AttributeType": "S"},
            {"AttributeName": "GSI2PK", "AttributeType": "S"},
            {"AttributeName": "GSI2SK", "AttributeType": "S"},
        ],
        "KeySchema": [
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "GSI2",
                "KeySchema": [
                    {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
        ],
    }


class DynamoDBClient:
    """Thin, safe wrapper around a single-table DynamoDB boto3 Table."""

    def __init__(self, settings: Settings, *, table: Any | None = None) -> None:
        self.settings = settings
        self.table_name = settings.dynamodb_table_name
        if table is not None:
            self._table = table
            self._resource = None
        else:
            endpoint_url = settings.dynamodb_endpoint_url or settings.aws_endpoint_url
            kwargs: dict[str, Any] = {"region_name": settings.aws_region}
            if endpoint_url:
                kwargs["endpoint_url"] = endpoint_url
            self._resource = boto3.resource("dynamodb", **kwargs)
            self._table = self._resource.Table(self.table_name)

    @property
    def table(self) -> Any:
        return self._table

    def health_check(self) -> bool:
        """Verify table reachability via DescribeTable."""
        try:
            _ = self._table.table_status
            return True
        except Exception:
            return False

    def put_item(
        self,
        item: dict[str, Any],
        *,
        condition_expression: str | None = None,
        expression_attribute_names: dict[str, str] | None = None,
        expression_attribute_values: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"Item": to_dynamodb_value(item)}
        if condition_expression:
            params["ConditionExpression"] = condition_expression
        if expression_attribute_names:
            params["ExpressionAttributeNames"] = expression_attribute_names
        if expression_attribute_values:
            params["ExpressionAttributeValues"] = to_dynamodb_value(expression_attribute_values)
        try:
            self._table.put_item(**params)
            return from_dynamodb_value(item)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code == "ConditionalCheckFailedException":
                raise ConflictError("Conditional write failed: item already exists or version conflict") from exc
            raise ExternalServiceError("DynamoDB write failed") from exc

    def get_item(self, pk: str, sk: str, *, consistent_read: bool = False) -> dict[str, Any] | None:
        try:
            resp = self._table.get_item(Key={"PK": pk, "SK": sk}, ConsistentRead=consistent_read)
        except ClientError as exc:
            raise ExternalServiceError("DynamoDB read failed") from exc
        item = resp.get("Item")
        return from_dynamodb_value(item) if item else None

    def delete_item(self, pk: str, sk: str, *, condition_expression: str | None = None) -> None:
        params: dict[str, Any] = {"Key": {"PK": pk, "SK": sk}}
        if condition_expression:
            params["ConditionExpression"] = condition_expression
        try:
            self._table.delete_item(**params)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code == "ConditionalCheckFailedException":
                raise ConflictError("Conditional delete failed") from exc
            raise ExternalServiceError("DynamoDB delete failed") from exc

    def query(
        self,
        *,
        pk_value: str,
        sk_prefix: str | None = None,
        index_name: str | None = None,
        pk_attr: str = "PK",
        sk_attr: str = "SK",
        limit: int = 25,
        cursor: str | None = None,
        scan_forward: bool = False,
    ) -> tuple[list[dict[str, Any]], str | None]:
        condition = Key(pk_attr).eq(pk_value)
        if sk_prefix:
            condition = condition & Key(sk_attr).begins_with(sk_prefix)

        params: dict[str, Any] = {
            "KeyConditionExpression": condition,
            "Limit": max(1, min(limit, 100)),
            "ScanIndexForward": scan_forward,
        }
        if index_name:
            params["IndexName"] = index_name
        start_key = decode_cursor(cursor)
        if start_key:
            params["ExclusiveStartKey"] = start_key

        try:
            resp = self._table.query(**params)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ValidationException" and cursor:
                raise ValidationError("Invalid pagination cursor") from exc
            raise ExternalServiceError("DynamoDB query failed") from exc

        items = [from_dynamodb_value(i) for i in resp.get("Items", [])]
        next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
        return items, next_cursor

    def query_gsi1(
        self,
        gsi1_pk: str,
        *,
        sk_prefix: str | None = None,
        limit: int = 25,
        cursor: str | None = None,
        scan_forward: bool = False,
    ) -> tuple[list[dict[str, Any]], str | None]:
        return self.query(
            pk_value=gsi1_pk,
            sk_prefix=sk_prefix,
            index_name="GSI1",
            pk_attr="GSI1PK",
            sk_attr="GSI1SK",
            limit=limit,
            cursor=cursor,
            scan_forward=scan_forward,
        )

    def query_gsi2(
        self,
        gsi2_pk: str,
        *,
        sk_prefix: str | None = None,
        limit: int = 25,
        cursor: str | None = None,
        scan_forward: bool = False,
    ) -> tuple[list[dict[str, Any]], str | None]:
        return self.query(
            pk_value=gsi2_pk,
            sk_prefix=sk_prefix,
            index_name="GSI2",
            pk_attr="GSI2PK",
            sk_attr="GSI2SK",
            limit=limit,
            cursor=cursor,
            scan_forward=scan_forward,
        )

    def ensure_table_exists(self) -> None:
        """Create table with GSIs if missing (intended for local dev / tests)."""
        if self._resource is None:
            return
        try:
            self._table.load()
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
                raise
            schema = table_schema_definition(self.table_name)
            self._resource.create_table(**schema)
            self._table.wait_until_exists()
