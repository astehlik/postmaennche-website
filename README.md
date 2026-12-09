# postmaennche-website

The landing page of [Postmännche](https://github.com/astehlik/postmaennche) at
[www.postmaennche.de](https://www.postmaennche.de), in German (`public/de/`) and English (`public/en/`).

The site is static. `scripts/build.py` copies `public/` to `dist/` and fills in two values from the environment:

- `APP_URL`, where "Open chat" leads.
- `IMPRINT_ADDRESS`, the name, postal address and further contact lines of the imprint, one per line. Without it, the
  imprint and privacy page `legal.html` is left out and its footer links are hidden.

`public/.htaccess` redirects `/` by `Accept-Language` to `/de/` or `/en/`, serves `/de/legal` and `/en/legal` and sets
the security headers. The site sets no cookies and loads nothing from other servers.

## Deployment

Every push to `main` builds the site and uploads `dist/` with rsync to Uberspace (workflow `deploy.yml`). The workflow
reads the variables `APP_URL`, `IMPRINT_ADDRESS`, `DEPLOY_TARGET` and `DEPLOY_KNOWN_HOSTS` and the secret
`DEPLOY_KEY`; on the server that key may only write into the site's directory (`rrsync -wo`). The repository settings,
variables and key are managed with Pulumi, the server side with Ansible, both outside this repository.

## Local preview

```sh
APP_URL=https://chat.example.org/app/ IMPRINT_ADDRESS=$'Name\nStreet 1\n12345 City' python3 scripts/build.py
python3 -m http.server -d dist 8000   # open http://localhost:8000/de/; .htaccess does not apply here
```

## Licence

MPL-2.0 like Postmännche, see `LICENSE`. The fonts in `public/landing/fonts/` are under the SIL Open Font License; their
licence texts lie next to them.
