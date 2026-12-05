# One Lambda image for every pipeline function; infra/app/template.yaml picks the handler per
# function (ImageConfig.Command). Build context is the repository root (see .dockerignore).
#
#   docker build -f pipeline/Dockerfile -t canopy-pipeline .          # what sam build runs
#   docker run --rm -p 9000:8080 canopy-pipeline canopy_pipeline.aws.handlers.api_handler
#
# arm64 (Graviton) is cheaper per GB-second; numpy and rasterio ship aarch64 wheels.
ARG BASE=public.ecr.aws/lambda/python:3.12-arm64
FROM ${BASE}

# Pinned from uv.lock: uv export --package canopy-pipeline --extra ingest --no-dev --no-emit-workspace
COPY pipeline/requirements-lambda.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt --target "${LAMBDA_TASK_ROOT}" && rm /tmp/requirements.txt

COPY pipeline/src/canopy_pipeline ${LAMBDA_TASK_ROOT}/canopy_pipeline
# The pipeline reads its config from next to the package (canopy_pipeline/config.py). Deploy the
# image and data/<v>/config.json together so the browser and the pipeline agree.
COPY config/app.json ${LAMBDA_TASK_ROOT}/canopy_pipeline/app.json

CMD ["canopy_pipeline.aws.handlers.api_handler"]
