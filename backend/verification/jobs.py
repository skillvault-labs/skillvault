"""Member 4 worker hooks for the existing ASSESSMENT_EVALUATION / INTERVIEW_EVALUATION job types.

The backend route must first persist private state with start/start_assessment,
then claim a submission in its existing authenticated record and enqueue a job
with the private session/question IDs and a reference to the immutable answer.
No candidate-supplied grading values or hidden keys belong in the queue.
"""
from hashlib import sha256

from .integration import to_public_state
from .service import ConflictError, PermissionError


class VerificationJobHandlers:
    def __init__(self, service, load_submission, load_skill):
        """Async loaders must bind every read to job.owner_user_id.

        load_submission(job) -> (session_id, question_id, answer)
        load_skill(user_id, repository_id, analysis_id, commit_sha, skill_id)
            -> validated SkillContext
        """
        self.service = service
        self.load_submission = load_submission
        self.load_skill = load_skill

    async def _run(self, job, kind):
        user_id = job.owner_user_id
        session_id, question_id, answer = await self.load_submission(job)
        session = await self.service.store.get(session_id, user_id)
        if (not session or session.user_id != user_id or session.kind != kind or
                session.repository_id != job.repository_id):
            raise PermissionError("Verification job unavailable")
        # Recover a completed submission after an SQS retry without double grading.
        digest = sha256(answer.encode()).hexdigest()
        previous = next((ev for ev in session.evaluations if ev.question_id == question_id), None)
        if previous:
            if previous.answer_digest != digest:
                raise ConflictError("Submission content changed")
            return to_public_state(session)
        skill = await self.load_skill(user_id, session.repository_id, session.analysis_id,
                                      session.commit_sha, session.skill_id)
        if kind == "assessment":
            await self.service.submit_assessment(user_id=user_id, session_id=session_id,
                question_id=question_id, answer=answer, skill=skill)
        else:
            await self.service.respond(user_id=user_id, session_id=session_id,
                question_id=question_id, answer=answer, skill=skill)
        updated = await self.service.store.get(session_id, user_id)
        if updated is None:
            raise RuntimeError("Verification state unavailable after submission")
        return to_public_state(updated)

    async def assessment(self, job):
        return await self._run(job, "assessment")

    async def interview(self, job):
        return await self._run(job, "interview")

    def register(self, worker):
        from backend.schemas.common import JobType
        worker.register_handler(JobType.ASSESSMENT_EVALUATION, self.assessment)
        worker.register_handler(JobType.INTERVIEW_EVALUATION, self.interview)
