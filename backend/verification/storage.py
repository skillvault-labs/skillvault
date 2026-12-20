"""Private owner-scoped storage adapter for Member 4's DynamoDBClient.

Items live separately from public AssessmentRecord/InterviewSession so the
existing API serializers cannot accidentally expose hidden rubric material.
"""
import asyncio
from hashlib import sha256

from .schemas import InterviewSession


class DynamoVerificationStore:
    def __init__(self, db, conflict_exception: type[Exception]):
        self.db = db
        self.conflict_exception = conflict_exception

    @staticmethod
    def _keys(user_id, session_id):
        return f"VERIFY#{sha256(user_id.encode()).hexdigest()}", f"SESSION#{session_id}"

    def _item(self, session):
        pk, sk = self._keys(session.user_id, session.session_id)
        return {"PK": pk, "SK": sk, **session.model_dump(mode="json")}

    async def create(self, session):
        await asyncio.to_thread(self.db.put_item, self._item(session),
                                condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)")

    async def get(self, session_id, user_id):
        item = await asyncio.to_thread(self.db.get_item, *self._keys(user_id, session_id), consistent_read=True)
        if item is None:
            return None
        session = InterviewSession.model_validate({k: v for k, v in item.items() if k not in {"PK", "SK"}})
        return session if session.user_id == user_id and session.session_id == session_id else None

    async def compare_and_swap(self, session, expected_version):
        if session.version != expected_version + 1:
            return False
        try:
            await asyncio.to_thread(self.db.put_item, self._item(session),
                condition_expression="#version = :version AND #owner = :owner",
                expression_attribute_names={"#version": "version", "#owner": "user_id"},
                expression_attribute_values={":version": expected_version, ":owner": session.user_id})
        except self.conflict_exception:
            return False
        return True
