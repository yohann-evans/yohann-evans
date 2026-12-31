"""Collect real account data from the GitHub GraphQL API (standard library only)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

API_URL = "https://api.github.com/graphql"


class GitHubError(RuntimeError):
    """The API could not provide complete data."""


@dataclass
class Streak:
    days: int
    start: date | None = None
    end: date | None = None


@dataclass
class Language:
    name: str
    color: str
    share: float  # 0..1


@dataclass
class Project:
    name: str
    description: str
    url: str


@dataclass
class ProfileData:
    """None means "unavailable" and is rendered as a dash, never as zero."""

    lifetime: int | None = None
    first_year: int | None = None
    last_year: int | None = None
    current_streak: Streak | None = None
    longest_streak: Streak | None = None
    public_repos: int | None = None
    languages: list[Language] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    weekly: list[int] = field(default_factory=list)  # oldest first, last one ends today
    updated: date | None = None


# --- Pure calculations (covered by tests) -----------------------------------


def compute_streaks(days: dict[date, int]) -> tuple[Streak, Streak]:
    """Return (current, longest). A day still at zero today does not end a streak."""
    longest = run = Streak(0)
    for day in sorted(d for d, count in days.items() if count > 0):
        if run.end is not None and day - run.end == timedelta(days=1):
            run = Streak(run.days + 1, run.start, day)
        else:
            run = Streak(1, day, day)
        if run.days > longest.days:
            longest = run
    alive = run.end is not None and (max(days) - run.end).days <= 1
    return (run if alive else Streak(0)), longest


def weekly_totals(days: dict[date, int], today: date, weeks: int = 52) -> list[int]:
    """Contributions per 7-day window, oldest first; the last window ends today."""
    return [
        sum(days.get(today - timedelta(days=7 * w + d), 0) for d in range(7))
        for w in reversed(range(weeks))
    ]


def aggregate_languages(repos: list[dict], max_shown: int) -> list[Language]:
    """Sum byte counts per language across repositories, largest first."""
    sizes: dict[str, int] = {}
    colors: dict[str, str] = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or "#8b949e"
    total = sum(sizes.values())
    if not total:
        return []
    ranked = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))
    if len(ranked) > max_shown:
        shown, rest = ranked[: max_shown - 1], ranked[max_shown - 1 :]
    else:
        shown, rest = ranked, []
    result = [Language(name, colors[name], size / total) for name, size in shown]
    if rest:
        result.append(Language("Other", "#8b949e", sum(s for _, s in rest) / total))
    return result


# --- API access --------------------------------------------------------------


class GitHubClient:
    def __init__(self, token: str):
        self._token = token

    def query(self, query: str, **variables) -> dict:
        request = urllib.request.Request(
            API_URL,
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "User-Agent": "profile-readme-generator",
            },
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    payload = json.load(response)
                break
            except urllib.error.HTTPError as error:
                if error.code < 500 or attempt == 3:
                    raise GitHubError(f"GitHub API returned HTTP {error.code}") from error
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt == 3:
                    raise GitHubError(f"GitHub API unreachable: {error}") from error
            time.sleep(2**attempt)
        if payload.get("errors"):
            messages = "; ".join(e.get("message", "unknown") for e in payload["errors"])
            raise GitHubError(f"GraphQL error: {messages}")
        return payload["data"]


ACCOUNT_QUERY = """
query($login: String!) {
  viewer { login }
  user(login: $login) {
    publicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
    contributionsCollection {
      contributionYears
      contributionCalendar { totalContributions }
    }
  }
}"""

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""

REPOS_QUERY = """
query($login: String!, $privacy: RepositoryPrivacy, $cursor: String) {
  user(login: $login) {
    repositories(first: 50, after: $cursor, ownerAffiliations: OWNER, privacy: $privacy) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        isFork
        languages(first: 100) { edges { size node { name color } } }
      }
    }
  }
}"""

PROJECT_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) { name description url }
}"""


def fetch_contribution_days(
    client: GitHubClient, login: str, first_year: int, now: datetime
) -> dict[date, int]:
    """The API caps each query at one year, so walk the history year by year."""
    days: dict[date, int] = {}
    for year in range(first_year, now.year + 1):
        start = datetime(year, 1, 1, tzinfo=timezone.utc)
        end = min(datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc), now)
        data = client.query(
            YEAR_QUERY,
            login=login,
            **{"from": start.isoformat(), "to": end.isoformat()},
        )
        calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                # Keyed by date: a day can never be counted twice.
                days[date.fromisoformat(day["date"])] = day["contributionCount"]
    return days


def fetch_repositories(client: GitHubClient, login: str, options: dict) -> list[dict]:
    excluded = {name.lower() for name in options["exclude_repositories"]}
    privacy = None if options["include_private"] else "PUBLIC"
    repos, cursor = [], None
    while True:
        data = client.query(REPOS_QUERY, login=login, privacy=privacy, cursor=cursor)
        page = data["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return [
        repo
        for repo in repos
        if repo["name"].lower() not in excluded
        and (options["include_forks"] or not repo["isFork"])
    ]


def resolve_projects(entries: list[dict], client: GitHubClient | None) -> list[Project]:
    """Values written in the configuration win over those from the API."""
    projects = []
    for entry in entries:
        remote: dict = {}
        slug = entry.get("repository", "")
        if slug and client:
            owner, name = slug.split("/", 1)
            remote = client.query(PROJECT_QUERY, owner=owner, name=name)["repository"]
        projects.append(
            Project(
                name=entry.get("name") or remote.get("name") or slug.split("/")[-1],
                description=entry.get("description") or remote.get("description") or "",
                url=entry.get("url")
                or remote.get("url")
                or (f"https://github.com/{slug}" if slug else ""),
            )
        )
    return projects


def collect(config: dict, token: str) -> ProfileData:
    client = GitHubClient(token)
    login = config["username"]
    now = datetime.now(timezone.utc).replace(microsecond=0)

    account = client.query(ACCOUNT_QUERY, login=login)
    if config["languages"]["include_private"]:
        if account["viewer"]["login"].lower() != login.lower():
            raise GitHubError(
                "include_private is on, but the token does not belong to "
                f"{login}. Add a personal token as the PROFILE_TOKEN secret."
            )

    user = account["user"]
    collection = user["contributionsCollection"]
    first_year = min(collection["contributionYears"], default=now.year)
    days = fetch_contribution_days(client, login, first_year, now)
    current, longest = compute_streaks(days)

    return ProfileData(
        lifetime=sum(days.values()),
        first_year=first_year,
        last_year=collection["contributionCalendar"]["totalContributions"],
        current_streak=current,
        longest_streak=longest,
        public_repos=user["publicRepos"]["totalCount"],
        languages=aggregate_languages(
            fetch_repositories(client, login, config["languages"]),
            config["languages"]["max_shown"],
        ),
        projects=resolve_projects(config["projects"], client),
        weekly=weekly_totals(days, now.date()),
        updated=now.date(),
    )
