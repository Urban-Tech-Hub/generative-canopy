#!/usr/bin/env bash
# Deploy the landing page in site/ to https://generativecanopy.urbantech.info
#   scripts/deploy_site.sh          create/update the stack, then upload
#   scripts/deploy_site.sh upload   upload only (after editing site/)
set -euo pipefail
cd "$(dirname "$0")/.."

STACK=generative-canopy-site
REGION=us-east-1
ZONE_ID=$(aws route53 list-hosted-zones-by-name --dns-name urbantech.info \
  --query 'HostedZones[0].Id' --output text | sed 's|/hostedzone/||')

# Password gate: .site-auth (gitignored) holds one line, "user:password".
# Put "off" in it to remove the gate. With no file, the stack keeps what it has.
PARAMS=(HostedZoneId="$ZONE_ID")
if [[ -f .site-auth ]]; then
  AUTH=$(head -n 1 .site-auth)
  if [[ "$AUTH" == "off" ]]; then
    PARAMS+=(BasicAuthUser= BasicAuthPassword=)
  else
    PARAMS+=(BasicAuthUser="${AUTH%%:*}" BasicAuthPassword="${AUTH#*:}")
  fi
fi

if [[ "${1:-}" != "upload" ]]; then
  aws cloudformation deploy --region "$REGION" --stack-name "$STACK" \
    --template-file infra/site.yaml --no-fail-on-empty-changeset \
    --parameter-overrides "${PARAMS[@]}" \
    --tags project=generative-canopy
fi

out() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
BUCKET=$(out BucketName)
DIST=$(out DistributionId)

aws s3 sync site/ "s3://$BUCKET/" --delete --exclude ".DS_Store" \
  --cache-control "public, max-age=300"
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" \
  --query 'Invalidation.Id' --output text
echo "Deployed: $(out Url)"
