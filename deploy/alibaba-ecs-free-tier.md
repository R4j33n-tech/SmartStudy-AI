# Alibaba Cloud ECS free-tier deployment

This single-instance setup uses a persistent SQLite database and a Docker named
volume for uploaded study materials. It avoids paid RDS and OSS resources. It is
intended for a small demo/portfolio deployment, not high availability.

## Before you start

- Confirm the Alibaba Cloud account is eligible for the ECS free trial and check
  the resource card and billing terms in the account console.
- The sample free ECS offer is 1 vCPU, 1 GiB RAM, a 40 GB system disk, and 1 Mbps
  bandwidth for one year. Eligibility and availability vary by account/region.
- The free-trial program requires identity verification and a supported payment
  method. Never continue if the console shows a charge or asks for a paid add-on.
- Use Singapore for a nearby active region for Indian users; the former Mumbai
  region is listed as decommissioned in current Alibaba Cloud ECS documentation.
- This app needs a Gemini API key for AI features. Password-reset email also
  needs SMTP settings. Add these only to `.env.production` on the ECS host.

## Deploy

1. Create an eligible ECS free-tier instance in Singapore. Do not enable paid
   add-ons. Open only SSH from your own IP and HTTP/HTTPS as needed.
2. Install Docker Engine and Docker Compose on the instance. Clone this repo into
   `/opt/smartstudy-ai` and run commands from that directory.
3. Copy `.env.production.example` to `.env.production`. Generate a random
   `SECRET_KEY` with `openssl rand -hex 32`, then set provider keys in this
   server-side file; do not commit or share it.
4. Start the app with `docker compose up -d --build` and inspect it with
   `docker compose ps` and `docker compose logs --tail=100 smartstudy`.
5. Configure the included Nginx example as an HTTP reverse proxy, then visit
   `http://<ECS-public-IP>/`. The app health endpoint is
   `http://<ECS-public-IP>/api/health`.

The sample compose file binds the app to localhost on port 8000. `nginx-http.conf`
is an IP-only HTTP starter. For secure public sign-in, add a domain and HTTPS,
then set `SESSION_COOKIE_SECURE=true`. Do not expose port 8000 or the database
to the public internet. A free trial can expire or stop if eligibility changes;
check the Alibaba billing console before and during use. Storage/uploads remain
in the Docker volume named `smartstudy_data` on that instance and need a separate
backup before replacing or releasing it.
