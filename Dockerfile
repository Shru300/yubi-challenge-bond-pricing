# Zero third-party dependencies: the only pinned artefact is the interpreter.
FROM python:3.12.7-slim-bookworm
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
WORKDIR /app
COPY . /app
CMD ["sh", "-c", "python -m unittest discover -s tests && python -m bondengine.cli demo"]
