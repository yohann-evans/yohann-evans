# Maintaining the profile

`README.md` and `assets/` are generated. Edit `config/profile.json`, push to `main`, and the
**Update profile** workflow rebuilds everything. It also runs daily at 04:17 UTC and can be started
by hand from the Actions tab (**Run workflow**). GitHub's image cache can delay changes by about 5 minutes.

## Configuration

| Key | Purpose |
| --- | --- |
| `name`, `introduction`, `footer` | Page text |
| `subtitle` | Used only in the image description and the text version |
| `terminal.lines` | Commands typed in the terminal, each with a list of `output` lines. `{name}` prints your name in large type, `{introduction}` prints the introduction |
| `languages.include_private` | Count private repositories. Off by default, see below |
| `languages.include_forks` | Count forks. Off by default |
| `languages.exclude_repositories` | Repositories to ignore. This one is excluded so its generator does not skew the result |
| `languages.max_shown` | Number of entries before the rest is grouped as "Other" |
| `projects` | Projects under "Currently working on" |
| `internship` | Status, dates, field and contact address. Set `enabled` to `false` to hide the section |
| `links` | Links under the image, for example `{ "label": "LinkedIn", "url": "https://..." }` |

A project only needs `repository`. Its name, description and URL come from GitHub unless you override them:

```json
{ "repository": "owner/repo", "name": "Shown name", "description": "Shown text", "url": "https://..." }
```

`repository` can be left out for a project that is not on GitHub.

## Token

No setup is needed. To count private repositories in the language bar, create a personal access token
that can read them, save it as the `PROFILE_TOKEN` repository secret, then set `include_private` to `true`.
Private language names and shares then become public on the profile.

## How the numbers are computed

- **Lifetime contributions**: the API returns one year at a time, so every year is fetched and summed by day.
- **Last year's contributions**: GitHub's own total for the past 12 months.
- **Contributions per week**: the past 52 windows of 7 days, the last one ending today.
- **Streaks**: consecutive days with a contribution. A day with nothing yet today does not break a streak.
- **Private contributions** are included when your GitHub profile shows them (**Contribution settings >
  Private contributions**, above the graph). Turning that off lowers the totals and streaks at the next update.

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
