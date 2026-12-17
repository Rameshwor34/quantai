# QuantAI API container image (AWS Lambda, ap-south-1).
# Build context is the repository root so the image can include src/quantai and the
# public-safe web data (precomputed runs, aggregate metrics, synthetic returns sets).
# No raw data, no secrets. Research and education only. Not financial advice.
FROM public.ecr.aws/lambda/python:3.12

WORKDIR ${LAMBDA_TASK_ROOT}

COPY apps/api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY apps/api/quantai_api/ ./quantai_api/
COPY artifacts/public/web/ ./data/web/

ENV PYTHONPATH="${LAMBDA_TASK_ROOT}/src:${LAMBDA_TASK_ROOT}"
ENV QUANTAI_WEB_DATA_DIR="${LAMBDA_TASK_ROOT}/data/web"

CMD ["quantai_api.main.handler"]
