# Maintaining the profile

`README.md` and `assets/` are generated. Edit `config/profile.json`, push to `main`, and the
**Update profile** workflow rebuilds everything. It also runs daily at 04:17 UTC and can be started
by hand from the Actions tab (**Run workflow**). GitHub's image cache can delay changes by about 5 minutes.

## Configuration

| Key | Purpose |
| --- | --- |
| `name`, `subtitle`, `introduction`, `footer` | Page text |
| `terminal.lines` | Commands typed in the terminal, each with an optional `output` (about 38 characters at most) |
| `languages.include_private` | Count private repositories. Off by default, see below |
| `languages.include_forks` | Count forks. Off by default |
| `languages.exclude_repositories` | Repositories to ignore. This one is excluded so its generator does not skew the result |
| `languages.max_shown` | Number of entries before the rest is grouped as "Other" |
| `projects` | Projects under "Currently working on" |
| `internship` | Status, dates and field. Set `enabled` to `false` to hide the section |
| `links` | Links under the image, for example `{ "label": "LinkedIn", "url": "https://..." }` |

A project only needs `repository`. Its name, description and URL come from GitHub unless you override them:

```json
{ "repository": "owner/repo", "name": "Shown name", "description": "Shown text", "url": "https://..." }
```

`repository` can be left out for a project that is not on GitHub.

## Token

The workflow runs without setup, but its default token cannot see contributions made in private
repositories. The totals and streaks are then lower than on your GitHub profile, and the page says
"public activity only". To get the full numbers:

1. Create a [classic token](https://github.com/settings/tokens/new?scopes=read:user&description=profile-readme) with only the `read:user` scope.
2. Save it as `PROFILE_TOKEN` in this repository's **Settings > Secrets and variables > Actions**.
3. Run the workflow. When the token expires, the workflow fails until you replace it.

To count private repositories in the language bar as well, the token needs the broader `repo` scope and
`include_private` must be `true`.
Private language names and shares then become public on the profile.

## How the numbers are computed

- **Lifetime contributions**: the API returns one year at a time, so every year is fetched and summed by day.
- **Last year's contributions**: GitHub's own total for the past 12 months.
- **Streaks**: consecutive days with a contribution. A day with nothing yet today does not break a streak.
- **Private contributions** need `PROFILE_TOKEN`, and must be enabled in your GitHub profile settings.

If the API fails, the workflow fails and the previous version stays online.

## Working locally

Python 3.11 or later, no packages to install.

```sh
python -m unittest discover -s tests
python scripts/build.py --offline   # layout preview, numbers shown as dashes
GITHUB_TOKEN=... python scripts/build.py
```

The preview overwrites the generated files. Discard it with `git restore README.md assets`.

| File | Role |
| --- | --- |
| `scripts/github_data.py` | API queries and calculations |
| `scripts/render.py` | Layout, colours and animations |
| `scripts/build.py` | Writes the SVG files and the README |

The page is a single transparent SVG because GitHub removes CSS from READMEs: it is the only way for
the shooting stars to cross the whole page. There is one layout for wide columns and one for narrow ones.
