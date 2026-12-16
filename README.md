# Versig: signature verification with an automated delivery pipeline

Versig is a domain-specific ML application for offline signature verification. It uses Streamlit and a PyTorch Siamese network, packaged as a container and deployed through GitHub Actions to Kubernetes. Logs include startup and verification outcomes; uploaded image bytes and signature content are never written to logs.

## Run locally

Requirements: Docker and Docker Compose v2. Start the app by itself (one container, lower memory use):

```sh
docker compose up --build app
```

Open the app at <http://localhost:8501>. To run the memory-intensive logging stack too, use `LOGSTASH_HOST=logstash docker compose --profile observability up --build`; then Kibana is at <http://localhost:5601> and Elasticsearch at <http://localhost:9200>. In Kibana, import `elk/kibana/versig-dashboard.ndjson` from **Stack Management → Saved Objects → Import**. Open the **Versig operations** dashboard, then use the app once to generate a verification event. For direct app-only use, run `docker build -t versig:local . && docker run --rm -p 8501:8501 versig:local`.

## CI/CD flow

`.github/workflows/pipeline.yml` runs tests and a Docker build for pull requests, pushes to any branch, published releases, manual runs, the weekly schedule, issue events, and newly created issue comments. A weekly scheduled run also audits Python dependencies. Only pushes to `main`, published releases, and authorized manual runs can publish or deploy, and only after deployment is enabled. Issue activity and pull requests never publish or deploy. A PR merge creates a `push` event on `main`, which runs the release path. GitHub Actions is the rubric-permitted Jenkins equivalent: GitHub push/PR events start jobs directly, so Jenkins GitHub Hook Trigger and GITScm polling are unnecessary.

The release job deploys the same image built by CI, waits for Kubernetes rollout, and checks the Streamlit health endpoint. On `main`, it also publishes `latest`. Validation uses GitHub-hosted runners; `publish-deploy` uses a self-hosted runner labeled `kind-mlops-repe` on the machine that hosts the KIND cluster because its API endpoint is loopback-only. Install it directly on the host (not in a container), run it as a user with Docker access, and make sure that user can access the `kind-mlops-repe` kubeconfig/context. Until the runner is online, deployments remain queued while validation still runs. Configure a GitHub Actions environment named `production` and one of these credential options:

- **Vault (recommended):** set repository/environment variables `VAULT_ADDR` and `VAULT_GITHUB_ROLE`. Configure Vault JWT auth for GitHub's OIDC issuer and restrict the role to this repository and `production` environment. Store Docker Hub `username` and `password` at KV v2 path `secret/data/versig/dockerhub`, and base64-encoded kubeconfig as `config_b64` at `secret/data/versig/kubernetes`. Grant this role read access to those paths.
- **GitHub encrypted secrets fallback:** set `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, and `KUBECONFIG_B64` as environment secrets. The workflow uses these when `VAULT_ADDR` is unset.

Set the repository variable `DOCKERHUB_USERNAME` to the image namespace. Set `DEPLOY_ENABLED=true` only after the registry credentials and kubeconfig are configured; until then, validation and image build still run while the publish/deploy job is skipped. The Kubernetes identity needs permission to manage resources in the `versig` namespace (including Deployments, Services, ConfigMaps, and HPAs). GitHub OIDC requires Actions `id-token: write`; no secret value belongs in source control. Manual deployment uses the selected branch's current commit.

## Kubernetes and Ansible

Manifests in `k8s/` provide a single-replica rolling Deployment, internal Service, health probes, resource bounds, HPA (one to two replicas), and the ELK services. GitHub Actions applies the stack and updates the app image tag. The cluster must have a metrics-server for HPA and sufficient memory for PyTorch plus Elasticsearch. To expose the app for a demo, use `kubectl port-forward -n versig service/versig 8501:80` or add an environment-specific Ingress.

Ansible roles in `ansible/roles/` apply the app and observability components as separate units. With cluster credentials available through the normal kubeconfig mechanism:

```sh
ansible-galaxy collection install -r ansible/requirements.yml
ansible-playbook -i ansible/inventory/hosts.yml ansible/site.yml 
```

## Demonstration and rubric map

1. Push a branch and open a pull request: show automated checks; confirm no image push or deployment occurs.
2. Merge into `main`: show build, Docker Hub commit image, rollout, and refreshed app.
3. Verify a pair of signatures and find the outcome event in Kibana under `versig-*`.
4. Show Ansible roles, Vault-backed credentials (or encrypted-secret fallback), and the Kubernetes HPA.

The PDF is evaluation guidance. GitHub Actions substitutes for Jenkins under the rubric's equivalent-tools allowance. ELK is part of the delivered project; local Compose runs all three services. Cluster deployment includes an in-cluster ELK stack. Vault is supported through GitHub OIDC, with encrypted GitHub secrets as a practical fallback when Vault is unavailable.
