# Test runner image. Copy to qualification/runner/Dockerfile and keep qualification/runner/requirements.txt next
# to it, generated with `pip-compile --generate-hashes` (pytest, pytest-playwright, httpx, schemathesis,
# axe-playwright-python, pyotp, ldap3, python-dateutil). Browsers are installed at build time, never at run time.
#
# RUNNER_BASE is a Playwright for Python image or a Python 3.14 image pinned by digest; set it in qualification/.env.
ARG RUNNER_BASE
FROM ${RUNNER_BASE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    REQUESTS_CA_BUNDLE=/qa/ca/ca.crt \
    SSL_CERT_FILE=/qa/ca/ca.crt

COPY requirements.txt /tmp/requirements.txt
RUN pip install --require-hashes -r /tmp/requirements.txt \
    && python -m playwright install --with-deps chromium \
    && chmod -R a+rX /opt/browsers \
    && rm /tmp/requirements.txt

WORKDIR /qa
USER 10001:10001
CMD ["pytest", "--version"]
