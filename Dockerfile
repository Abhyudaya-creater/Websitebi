FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

WORKDIR /app

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source and schema
COPY schemas/ ./schemas/
COPY src/ ./src/

ENV PYTHONUNBUFFERED=1
ENV GOOGLE_CLOUD_PROJECT=martech-end-to-end-bi-project
ENV BQ_DATASET_ID=klaticrete_website_bi

# Default entrypoint runs standalone runner against the homepage
ENTRYPOINT ["python", "-m", "src.standalone_runner", "--url", "https://myklaticrete.com/"]
