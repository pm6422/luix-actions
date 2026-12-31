# Luix Actions

Shared GitHub Actions for the deployment and the notifications of the LuixTech projects.

| Action | What it does |
| --- | --- |
| `deploy` | Triggers an [Arcane](https://github.com/getarcaneapp/arcane) webhook and waits until `<app-url>/icon-512.png` answers |
| `notify` | Sends the result to [ntfy](https://ntfy.sh), with icon, button, images and duration |

Both skip their work when their URL is empty. A failed notification only shows a warning, a failed webhook fails the job.

## Usage

The repository of the app keeps the secrets `ARCANE_WEBHOOK_URL`, `NTFY_CI_URL` and `APP_URL`.

```yaml
steps:
  - name: Start timer
    run: echo "START_TIME=$(date +%s)" >> "$GITHUB_ENV"

  # Build and push the image here

  - name: Deploy
    uses: pm6422/luix-actions/deploy@v1
    with:
      webhook-url: ${{ secrets.ARCANE_WEBHOOK_URL }}
      app-url: ${{ secrets.APP_URL }}

  - name: Notify
    if: success() || failure()
    uses: pm6422/luix-actions/notify@v1
    with:
      ntfy-url: ${{ secrets.NTFY_CI_URL }}
      status: ${{ job.status }}
      app-name: My App
      app-url: ${{ secrets.APP_URL }}
      images: ghcr.io/me/my-app:latest
      start-time: ${{ env.START_TIME }}
```

List several images one per line. For packages, replace the defaults with `title`, `message`, `tags`, `icon-url`, `link-label` and `link-url`. All inputs are described in [`notify/action.yml`](notify/action.yml).

## Development

```bash
python3 tests/test.py
```

The tests use a local server and send nothing to ntfy or Arcane.

Projects use the tag `v1`. Move it only for changes that work without editing the projects; anything else gets `v2`.

## License

[Apache License 2.0](LICENSE)
