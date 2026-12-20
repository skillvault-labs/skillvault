# SkillVault on Render (free compute preview)

This deployment is for a hackathon demonstration, not an always-on production system. Both Render services use Free compute. The HTTP API and real SQS worker run together with one inference job at a time. Render can sleep, restart, or exhaust shared free hours; durable messages remain in AWS but cannot be consumed while the service is asleep. Do not use artificial keep-alive traffic. AWS usage, including Bedrock inference, may incur charges even on free Render compute. Check your account's credits, free usage and billing alerts before proceeding. The preview template avoids customer-managed KMS, CloudWatch dashboards, and paid Cognito threat protection; it is not equivalent to the full production infrastructure template.

## 1. AWS provisioning (requires account admin)

Use a newly authorized AWS admin session/profile in us-east-1, not an exposed or Bedrock-only IAM key. Review the template `infra/render-preview.yaml` and create a CloudFormation change set:

```sh
aws cloudformation deploy --region us-east-1 --stack-name skillvault-render-preview --template-file infra/render-preview.yaml --capabilities CAPABILITY_IAM --no-execute-changeset
```

Review the change set, cost and IAM resources in CloudFormation before executing it. Alternatively upload `infra/render-preview.yaml` in the CloudFormation console. Wait for CREATE_COMPLETE. Open the stack's Outputs. In IAM select RuntimeUserName and create a dedicated access key for the external Render API service. Do not create keys for the admin identity, reuse exposed keys, paste keys into chat, or put keys in Git. Use an AWS Bedrock API key authorized for the Mantle model, separately from the scoped runtime AWS credentials. Revoke the preview access key when finished.

## 2. Render Blueprint secrets

Supply these values on the Render Blueprint setup screen. No values are committed to Git.

| Render API variable | Source |
|---|---|
| AWS_ACCESS_KEY_ID | Dedicated RuntimeUserName access key |
| AWS_SECRET_ACCESS_KEY | Dedicated RuntimeUserName secret key |
| AWS_BEARER_TOKEN_BEDROCK | Authorized Bedrock API key |
| DYNAMODB_TABLE_NAME | TableName output |
| SQS_JOB_QUEUE_URL | JobQueueUrl output |
| SQS_DLQ_URL | JobDeadLetterQueueUrl output |
| S3_ARTIFACTS_BUCKET | ArtifactsBucketName output |
| COGNITO_USER_POOL_ID | UserPoolId output |
| COGNITO_APP_CLIENT_ID | UserPoolClientId output |

For the frontend, set NEXT_PUBLIC_COGNITO_USER_POOL_ID=UserPoolId and NEXT_PUBLIC_COGNITO_CLIENT_ID=UserPoolClientId. Render supplies the public URL references automatically. The frontend uses a same-origin BFF; direct browser cross-origin API access is denied. Auth remains Cognito and mocks stay disabled. Never copy AWS credentials into frontend settings.

## 3. Validate

After both services become live, check API `/health` and `/ready` (both dependency checks must be `ok`), then register/confirm/login via the frontend; import a public GitHub repository and wait while the real worker processes via AWS Bedrock and Strands; validate the evidence against its commit. A passing health check alone does not verify the queue or inference. The repository includes incomplete verification/assessment integration, so do not claim those flows are live without separate verification. After the demo, suspend the Render preview services to avoid consuming free hours, revoke the runtime access key, and review/clean up AWS resources. Retained resources require explicit cleanup after exporting any needed data.
