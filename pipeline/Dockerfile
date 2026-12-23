# Lambda image for the optional Technion raster-drop ingest function. The function was taken out
# of infra/app/template.yaml on Dec 8, 2026, so nothing builds or deploys this image for now.
# Build context is the repository root (see .dockerignore).
#
#   docker build -f pipeline/Dockerfile -t canopy-pipeline .
#   docker run --rm -p 9000:8080 canopy-pipeline
#
# arm64 (Graviton) is cheaper per GB-second; numpy and rasterio ship aarch64 wheels.
ARG BASE=public.ecr.aws/lambda/python:3.12-arm64
FROM ${BASE}

# Pinned from uv.lock: uv export --package canopy-pipeline --extra ingest --no-dev --no-emit-workspace
COPY pipeline/requirements-lambda.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt --target "${LAMBDA_TASK_ROOT}" && rm /tmp/requirements.txt

COPY pipeline/src/canopy_pipeline ${LAMBDA_TASK_ROOT}/canopy_pipeline
# The pipeline reads its config from next to the package (canopy_pipeline/config.py). The ingest
# uses dataVersion and the district settings from it; redeploy the stack after changing them.
COPY config/app.json ${LAMBDA_TASK_ROOT}/canopy_pipeline/app.json
COPY config/growth.json ${LAMBDA_TASK_ROOT}/canopy_pipeline/growth.json
COPY config/baseline.json ${LAMBDA_TASK_ROOT}/canopy_pipeline/baseline.json
COPY config/costs.json ${LAMBDA_TASK_ROOT}/canopy_pipeline/costs.json

CMD ["canopy_pipeline.aws.handlers.technion_ingest_handler"]
