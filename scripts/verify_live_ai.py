"""Run from repository root: python -m scripts.verify_live_ai PUBLIC_GITHUB_URL.
Makes real, potentially billable AWS requests. No credentials or source are logged.
"""
import argparse
import asyncio
import os
import sys

from backend.agents.repository_analysis import analyze_github_repository


async def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository_url")
    args = p.parse_args()
    if os.getenv("BEDROCK_API_MODE") != "mantle" or not os.getenv("AWS_BEARER_TOKEN_BEDROCK"):
        p.error("Configure BEDROCK_API_MODE=mantle and the Bedrock bearer token first")
    try:
        report, snapshot = await analyze_github_repository("live-public-repository", args.repository_url)
        if not any(skill.evidence for skill in report.competencies):
            raise ValueError("No validated evidence")
    except Exception as exc:
        print(f"Live analysis failed ({type(exc).__name__}); check configuration and authorised service access", file=sys.stderr)
        return 1
    print(f"AWS Mantle live repository analysis passed: {snapshot.commit_sha}")
    print(f"Source files sampled: {len(snapshot.files)} of {snapshot.eligible_files} eligible")
    print(f"Competencies: {len(report.competencies)}; provisional score: {report.overall_score:.1f}")
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
