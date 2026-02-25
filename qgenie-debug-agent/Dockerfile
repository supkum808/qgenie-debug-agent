FROM python:3.10-slim

WORKDIR /app

# Configure pip to use Qualcomm DevPI (needed to install qgenie-sdk) [1](https://qualcomm-confluence.atlassian.net/wiki/spaces/AACFM/pages/3149061772/QGenie+Usage)[4](https://qualcomm-confluence.atlassian.net/wiki/spaces/FIVEGSWINT/pages/536877488/WINE+MCP+-+Technical+Details)
ENV PIP_INDEX_URL=https://devpi.qualcomm.com/qcom/dev/+simple
ENV PIP_TRUSTED_HOST=devpi.qualcomm.com

RUN apt-get update && apt-get install -y \
    ca-certificates \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent/ agent/
COPY run.sh .
RUN chmod +x /app/run.sh

ENTRYPOINT ["/app/run.sh"]