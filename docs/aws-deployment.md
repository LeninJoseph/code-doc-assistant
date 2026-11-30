# Deploying to AWS

This procedure runs the app on one EC2 instance with Docker Compose. It needs no
code changes. It has not yet been tested against an AWS account.

## What you get

```mermaid
flowchart LR
	U[Your machine, localhost:8080] -->|Session Manager tunnel| F
	subgraph EC2[EC2 instance, no inbound ports]
		F[nginx and React] --> B[FastAPI]
		B --> D[(Docker volume on EBS)]
	end
	P[SSM Parameter Store] -->|API key, copied during setup| EC2
	B --> O[OpenAI]
	B --> G[GitHub]
```

The app has no authentication, so it is not published to the internet. Only
people with AWS permission to start a session on the instance can reach it.

It is a single server by design: repository records, the vector store and chat
history belong to one backend process. See [Limitations](#limitations).

AWS charges for the instance, its disk, snapshots and public IPv4 address.
OpenAI charges separately.

## Prerequisites

On your machine:

- An AWS account, with permission to manage EC2, IAM and Systems Manager.
- [AWS CLI version 2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html),
  signed in.
- The [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html).
- A default VPC in the chosen region.
- An OpenAI API key.

The instance clones the code from GitHub, so push the version you want to deploy.

Run steps 1 to 4 on your machine, in the same terminal.

```bash
export AWS_REGION=ap-south-1   # choose your region
export APP=code-doc-assistant
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
```

## 1. Store the API key

This keeps the key out of your shell history. Paste it and press Enter after the
first command.

```bash
read -rs OPENAI_API_KEY

aws ssm put-parameter \
  --name "/$APP/openai-api-key" \
  --type SecureString \
  --value "$OPENAI_API_KEY"

unset OPENAI_API_KEY
```

## 2. Create the instance role

The role lets Session Manager connect to the instance, and lets the instance read
this one parameter.

```bash
aws iam create-role --role-name "$APP-ec2" \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Principal": {"Service": "ec2.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }]
  }'

aws iam attach-role-policy --role-name "$APP-ec2" \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore

aws iam put-role-policy --role-name "$APP-ec2" \
  --policy-name read-openai-key \
  --policy-document "{
    \"Version\": \"2012-10-17\",
    \"Statement\": [{
      \"Effect\": \"Allow\",
      \"Action\": \"ssm:GetParameter\",
      \"Resource\": \"arn:aws:ssm:$AWS_REGION:$ACCOUNT_ID:parameter/$APP/openai-api-key\"
    }]
  }"

aws iam create-instance-profile --instance-profile-name "$APP-ec2"
aws iam add-role-to-instance-profile \
  --instance-profile-name "$APP-ec2" --role-name "$APP-ec2"
```

## 3. Create the security group

A new security group allows outbound traffic and no inbound traffic. Add no
inbound rules.

```bash
export SG_ID=$(aws ec2 create-security-group \
  --group-name "$APP" --description "$APP, no inbound access" \
  --query GroupId --output text)
```

## 4. Launch the instance

IAM changes can take a few seconds to apply. If this fails with an invalid
instance profile, wait and run it again.

```bash
export AMI_ID=$(aws ssm get-parameter \
  --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)

export INSTANCE_ID=$(aws ec2 run-instances \
  --image-id "$AMI_ID" \
  --instance-type t3.medium \
  --iam-instance-profile Name="$APP-ec2" \
  --security-group-ids "$SG_ID" \
  --associate-public-ip-address \
  --metadata-options HttpTokens=required \
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":30,"VolumeType":"gp3","Encrypted":true,"DeleteOnTermination":false}}]' \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$APP}]" \
  --query 'Instances[0].InstanceId' --output text)

aws ec2 wait instance-status-ok --instance-ids "$INSTANCE_ID"
echo "$INSTANCE_ID"
```

The public IP address is used for outbound traffic, to reach GitHub, OpenAI and
AWS. The disk is kept if the instance is terminated.

## 5. Install and start the app

Connect to the instance:

```bash
aws ssm start-session --target "$INSTANCE_ID"
```

Run the rest of this step **on the instance**. Switch to the root user:

```bash
sudo -i
```

Install Docker from
[Docker's repository](https://docs.docker.com/engine/install/ubuntu/), and the
AWS CLI:

```bash
apt-get update
apt-get install -y ca-certificates curl git
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
snap install aws-cli --classic
```

Get the code:

```bash
git clone https://github.com/LeninJoseph/code-doc-assistant.git /opt/code-doc-assistant
cd /opt/code-doc-assistant
```

Create `backend/.env` from the stored key. Use the same region as before.

```bash
export AWS_REGION=ap-south-1

OPENAI_API_KEY=$(aws ssm get-parameter \
  --name /code-doc-assistant/openai-api-key --with-decryption \
  --query Parameter.Value --output text)

(umask 077; printf 'OPENAI_API_KEY=%s\n' "$OPENAI_API_KEY" > backend/.env)
unset OPENAI_API_KEY
```

To change a model, add `CHAT_MODEL_NAME` or `EMBEDDING_MODEL_NAME` to the same
file.

Start the app:

```bash
docker compose up -d --build
docker compose ps
```

Both services should be running, and the backend should be healthy. Type `exit`
twice to leave the instance.

## 6. Open the app

On your machine, start a tunnel and leave it running:

```bash
aws ssm start-session --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["8080"],"localPortNumber":["8080"]}'
```

Open http://localhost:8080, add a repository, wait for it to show `Completed`
and ask a question.

## Operations

Run these on the instance, after `sudo -i` and `cd /opt/code-doc-assistant`.

| Task | Command |
|---|---|
| View backend logs | `docker compose logs -f backend` |
| Deploy a new version | `git pull && docker compose up -d --build` |
| Restart | `docker compose restart` |
| Stop | `docker compose down` |

- A restart or deployment clears chat history, and marks a repository that is
  still being indexed as `Failed`.
- The containers start again after the instance reboots.
- Never run `docker compose down -v`: it deletes the indexed data.
- To change the API key, update the parameter with
  `aws ssm put-parameter --overwrite`, recreate `backend/.env` and run
  `docker compose up -d`.

### Back up

On your machine, take a snapshot of the disk. For a consistent copy, stop the app
first.

```bash
VOLUME_ID=$(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].BlockDeviceMappings[0].Ebs.VolumeId' --output text)

aws ec2 create-snapshot --volume-id "$VOLUME_ID" --description "$APP backup"
```

## Troubleshooting

| Problem | Check |
|---|---|
| `start-session` says the target is not connected | Wait a few minutes. Check the instance role and outbound internet access |
| Backend keeps restarting | `docker compose logs backend`; usually a missing or empty `OPENAI_API_KEY` |
| A repository shows `Failed` | The error on the repository, and the backend logs |
| The browser can't connect | The tunnel in step 6 is still running, and local port 8080 is free |

## Remove everything

This permanently deletes the indexed data. In a new terminal, set the variables
from Prerequisites again, and set `INSTANCE_ID`, `SG_ID` and `VOLUME_ID`. Get the
volume ID **before** terminating the instance, using the command under
[Back up](#back-up).

```bash
aws ec2 terminate-instances --instance-ids "$INSTANCE_ID"
aws ec2 wait instance-terminated --instance-ids "$INSTANCE_ID"
aws ec2 delete-volume --volume-id "$VOLUME_ID"
aws ec2 delete-security-group --group-id "$SG_ID"

aws iam remove-role-from-instance-profile \
  --instance-profile-name "$APP-ec2" --role-name "$APP-ec2"
aws iam delete-instance-profile --instance-profile-name "$APP-ec2"
aws iam delete-role-policy --role-name "$APP-ec2" --policy-name read-openai-key
aws iam detach-role-policy --role-name "$APP-ec2" \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
aws iam delete-role --role-name "$APP-ec2"

aws ssm delete-parameter --name "/$APP/openai-api-key"
```

Snapshots are not deleted by these commands.

## Limitations

This deployment suits a demo or a few trusted users.

| Limitation | What it would take to remove it |
|---|---|
| No sign-in; access is by tunnel only | Authentication, for example at an Application Load Balancer, with HTTPS |
| One instance; downtime during deployments and failures | Moving all state out of the backend process, as below |
| Repository records in a JSON file | A shared database, such as Amazon RDS or DynamoDB |
| Vector store on local disk | A shared vector store, such as a Chroma server or PostgreSQL with pgvector |
| Chat history in memory | A shared store, such as a database or ElastiCache |
| Indexing runs inside the web process | A job queue and separate workers, such as Amazon SQS |

The storage changes need new implementations of the interfaces in
`backend/services/ports.py`. Background indexing also needs changes to the API
and services.
