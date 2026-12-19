FROM python:3.12-slim-bookworm AS build
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.12-slim-bookworm
COPY --from=build /install /usr/local
WORKDIR /srv
COPY . .
USER 10001:10001
CMD ["uvicorn","main:app","--host","0.0.0.0"]
