# AWS integration

Amazon Bedrock is the genuine inference provider used by the intelligence workstream. Mantle was tested with `openai.gpt-oss-120b` after the earlier Bedrock Runtime Converse requests were rejected by the AWS account. Strands Agents orchestrates repository analysis, with validated structured reports.

| Service | Role | Status |
|---|---|---|
| Bedrock Mantle | Model inference | Actual local inference reported successful |
| Strands Agents SDK | Agent orchestration | Actual local pinned snapshot analysis reported successful |
| Cognito | Identity | Template and app integration; hosted configuration pending |
| DynamoDB | Durable state | Template and local testing; hosted configuration pending |
| SQS / DLQ | Background work and recovery | Template and job implementation; hosted worker unverified |
| S3 | Artifacts | Template/integration; hosted configuration pending |
| CloudFormation | Reproducible resource definitions | Full and preview templates; stack creation not confirmed |

Use `BEDROCK_API_MODE=mantle`, `BEDROCK_MODEL_ID=openai.gpt-oss-120b`, and a valid server-side `AWS_BEARER_TOKEN_BEDROCK`. Use a separate dedicated scoped AWS runtime identity for other services. The Mantle bearer token is not a replacement for DynamoDB/SQS/S3/Cognito credentials. Do not embed secrets in frontend or Git.

Follow [Render preview setup](render-preview.md) for exact CloudFormation output mappings. Review IAM, account/region model access, quotas, cost and retention before provisioning. Enable live tests only with authorized credentials and budget. Do not claim that AWS resources are live merely because CloudFormation templates are present.
