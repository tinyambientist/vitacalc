# VitaCalc

VitaCalc is a small nutrition calculator: an API written in Python (FastAPI) and one web page that uses it. It calculates body mass index, daily energy need and macronutrient targets. The service is small on purpose: this project is about packaging, deploying and observing it.

Author: Emir Küçükyılmaz

Course: ESOF401 Software Deployment and Maintenance, final assignment

## Architecture

![Architecture: code goes from GitHub through GitHub Actions to the container registry; metrics go from VitaCalc to Prometheus to Grafana; logs go from VitaCalc through Alloy and Loki to Grafana](docs/architecture.png)

The capsules on the grey background are the five containers. The arrows show where code, metrics and logs flow. The application only has to offer `/metrics` and write log lines to its standard output. Prometheus and Alloy collect them, so the application knows nothing about the monitoring tools.

## Endpoints

The links work after the start.

| Endpoint | Purpose | Example |
| --- | --- | --- |
| `/` | Web page with the calculators | <http://localhost:8080/> |
| `/health` | Health check | <http://localhost:8080/health> |
| `/bmi` | Body mass index | <http://localhost:8080/bmi?weight_kg=70&height_cm=175> |
| `/energy` | Daily energy need | <http://localhost:8080/energy?sex=male&age=25&weight_kg=70&height_cm=175&activity=moderate> |
| `/macros` | Protein, fat and carbohydrate targets | <http://localhost:8080/macros?target_kcal=2500&weight_kg=70&goal=maintain> |
| `/simulate/error` | Fails with 500 on purpose, for the demo | <http://localhost:8080/simulate/error> |
| `/metrics` | Metrics for Prometheus | <http://localhost:8080/metrics> |
| `/docs` | Interactive API documentation | <http://localhost:8080/docs> |

Input that is out of range is answered with 422, an unknown path with 404.

## Run it

### On your own computer

You need:

- Git
- Docker with Docker Compose. On Windows and macOS, start Docker Desktop first.
- Python 3.10 or newer for the two scripts. On Windows write `python` instead of `python3`.

The ports 8080, 3000, 9090 and 3100 must be free.

```bash
git clone https://github.com/tinyambientist/vitacalc
cd vitacalc
docker compose up -d --build
```

The first start downloads about 1 GB. If a page does not open yet, wait a minute and try again.

### In GitHub Codespaces

1. On the repository page choose **Code > Codespaces > Create codespace on main**.
2. In the terminal of the codespace run `docker compose up -d --build`.
3. Open the **Ports** tab. If a port is missing, choose **Add port** and type its number (8080, 3000, 9090 or 3100). Open the address with the globe icon. Use this address instead of `http://localhost` and the port number; the rest of a link, such as `/targets`, stays the same.

### Addresses

| Tool | Port | Address |
| --- | --- | --- |
| VitaCalc | 8080 | <http://localhost:8080> |
| Grafana | 3000 | <http://localhost:3000> (opens with the dashboard) |
| Prometheus | 9090 | <http://localhost:9090> |
| Loki | 3100 | <http://localhost:3100/ready> (no web page of its own, use Grafana) |

Alloy only forwards logs and has no published port.

To stop everything, run `docker compose down -v`. No data is kept, so the next start is clean.

## Generate traffic and look at the result

```bash
python3 scripts/generate_traffic.py --duration 120
```

The script sends valid requests, some invalid ones (422 and 404) and about 10% that fail on purpose (500). It runs for two minutes and prints its result only at the end. You can also send single requests by hand from the web page; the `=` on its red capsule causes a failure. Open these pages while the script is running:

- **Prometheus targets**, <http://localhost:9090/targets>: `vitacalc` is UP.
- **Prometheus alerts**, <http://localhost:9090/alerts>: `VitaCalcHighErrorRate` becomes pending and, after one minute above 5% failures, firing. `docker compose stop app` makes `VitaCalcDown` fire after about 30 seconds; `docker compose start app` ends it.
- **Grafana dashboard**, <http://localhost:3000/d/vitacalc>: service status, failed requests, request rate, status codes, response time and logs. The **Log level** selector filters the log panel.
- **Grafana Explore**, <http://localhost:3000/explore>: choose the Loki data source, switch to **Code** and run

  ```logql
  {service="vitacalc"} |= "request failed"
  ```

  to search the text of the lines, or

  ```logql
  {service="vitacalc", level="ERROR"}
  ```

  to filter by log level.

Run this command after the traffic script, within one hour. It checks the whole system and prints PASS or FAIL for each point. If a point is not ready, it keeps trying for up to two minutes.

```bash
python3 scripts/check_stack.py
```

## Run the tests

You need Python 3.11 or newer.

```bash
# Linux and macOS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

```powershell
# Windows
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest
```

## Pipeline

`.github/workflows/ci.yml` runs on every push to `main`, on pull requests and on demand. Each stage is one job and starts only if the previous stage succeeded.

1. **build**: installs the dependencies and compiles the code.
2. **test**: runs the automated tests.
3. **package**: builds the Docker image, starts it and calls two endpoints. On a push to `main` it also pushes the image to GitHub Container Registry, tagged with the commit hash and `latest`.
4. **stack**: starts all services with Docker Compose, generates traffic and checks that metrics and logs arrive and that the dashboard has data.

## Repository layout

```text
app/                      the application (static/ holds the web page and its font)
tests/                    automated tests
docs/                     architecture diagram
scripts/                  traffic generator and stack check
monitoring/prometheus/    scrape configuration and alert rules
monitoring/grafana/       data sources and dashboard
monitoring/alloy/         log collection
monitoring/loki/          log storage
Dockerfile                container image of the application
docker-compose.yml        starts the application and all tools
.github/workflows/ci.yml  the pipeline
```

## Note on access

Everyone who opens Grafana has administrator rights, without a login. That keeps passwords out of the repository, but it is meant for a local demo only. Run it only on a network you trust, do not expose it to the internet, and keep the forwarded ports private in Codespaces.

## Font

The web page uses Zalando Sans, published under the SIL Open Font License. The licence is in `app/static/fonts/OFL.txt`.
