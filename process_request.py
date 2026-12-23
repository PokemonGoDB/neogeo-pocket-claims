"""Process a claim.py issue on a disposable checkout of main."""
import argparse
import json
import os
import re
import subprocess
import urllib.error

import claim


class Reject(Exception):
    pass


class Review(Exception):
    pass


def verify_release(args, member, titles, mine):
    patches = titles.english(args.game)[1]
    if args.by not in [args.who] + member["credits"]:
        raise Reject("Unapproved credit. Ask the maintainer to register your alias.")
    if not mine and not any(p[0] == args.by for p in patches):
        raise Review("Claim this game in English first or request a catalog correction.")
    if claim.language(args.lang) != "English" or titles.english(args.game)[0] == "native":
        raise Review("This catalog only accepts English patches for non-native games automatically.")
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/releases/tag/([A-Za-z0-9._+-]{1,100})",
                         args.url, re.ASCII)
    if not match or match[1] not in member["sources"]:
        raise Review("A maintainer must approve this source. Use a public GitHub release tag URL.")
    repo, tag = match.groups()
    # Multi-game repositories prefix the version with a game slug.
    version = re.sub(r"^[vV](?=\d)", "", args.version)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}", version):
        raise Review("Provide a valid release version.")
    # Use the authenticated API quota only on GitHub, for the approved repository.
    base = claim.API + "/repos/" + repo
    try:
        source = json.loads(claim.http(base, claim.token()))
        release = json.loads(claim.http(base + "/releases/tags/" + tag, claim.token()))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise Reject("Public repository or release not found.") from e
        raise
    if (source["private"] or source["id"] != member["sources"][repo] or source["full_name"] != repo
            or release["html_url"] != args.url or release["tag_name"] != tag or release["draft"]):
        raise Reject("Release or repository did not match the approved source.")
    # A project may keep its original tag and update the public release title.
    suffix = r"[vV]?" + re.escape(version) + r"\Z"
    if not (re.search(r"(?:^|[-_])" + suffix, tag) or
            re.search(r"(?:^|\s)" + suffix, (release.get("name") or "").strip())):
        raise Review("The version must match the end of the release tag or title.")
    if release["prerelease"] and not args.partial:
        raise Review("Confirm completion for a prerelease.")


def apply(author_id, data):
    members, _ = claim.read("contributors.json", True)
    member = members.get(str(author_id))
    if not member:
        raise Reject("Account not enrolled. Use the contributor application in the README.")
    if not isinstance(data, dict) or not isinstance(data.get("command"), str):
        raise Reject("Invalid request.")
    command = data["command"]
    fields = {"claim": {"note", "status", "anyway"}, "done": set(), "drop": set(),
              "release": {"url", "by", "version", "partial"}}
    if command == "release" and not hasattr(claim, "cmd_release"):
        raise Reject("This board uses a separate patch catalog. Use done after releasing.")
    if command not in fields or data.keys() - fields[command] - {"game", "command", "lang", "who", "dry_run"}:
        raise Reject("Unsupported command or field.")
    for key, value in data.items():
        if key in ("anyway", "partial", "dry_run"):
            if type(value) is not bool:
                raise Reject("Expected true or false.")
        elif not isinstance(value, str) or len(value) > 300 or not value.isprintable():
            raise Reject("Use short, single-line text.")
    names = [name.casefold() for m in members.values() for name in [m["who"]] + m["credits"]]
    if len(names) != len(set(names)):
        raise Review("A maintainer must resolve duplicate translator credits.")
    who = member["who"]
    if not claim.same(data.get("who", who), who):
        raise Reject("You can only change your own projects.")
    titles = claim.Titles(True)
    game = data.get("game")
    if game not in titles.system:
        raise Reject("Use an exact game title.")
    lang = data.get("lang")
    if lang is not None and not re.fullmatch(r"[^\W\d_][\w ()-]{0,39}", lang):
        raise Reject("Invalid language.")
    args = argparse.Namespace(local=True, who=who, game=game, lang=lang)
    claims = claim.load_claims(True)[0]["claims"]
    own = [c for c in claims if claim.same(c["who"], who)]
    mine = any(c["game"] == game and claim.same(c["language"], claim.language(lang)) for c in own)
    if command == "claim":
        args.status = data.get("status", "working")
        args.note = data.get("note")
        args.anyway = False
        if args.status not in claim.STATUSES:
            raise Reject("Invalid claim status.")
        if data.get("anyway") or (not mine and len(own) >= member.get("claim_limit", 10)):
            raise Review("Shared claims and claims above your current limit need review.")
        if args.note and re.search(r":(?=\S)|(?<!\d)/|/(?!\d)|[<>\[\]@|\\`]|www\.", args.note, re.I):
            raise Review("Use a plain progress note without links or markup.")
        if claim.cmd_claim(args):
            return "Taken: Someone else already holds this claim."
    elif command == "release":
        args.by = data.get("by", who)
        args.url = data.get("url", "")
        args.version = data.get("version", "")
        args.partial = data.get("partial", False)
        verify_release(args, member, titles, mine)
        claim.cmd_release(args)
    else:
        claim.cmd_done(args)
    if claim.cmd_validate(args):
        raise RuntimeError("Invalid resulting board")
    claim.cmd_render(args)
    return "Accepted: %s %s" % (command, game)


def git(*args):
    subprocess.run(["git", *args], check=True)


def process(issue, data):
    for attempt in range(5):
        if attempt:
            git("fetch", "origin", "main")
            git("reset", "--hard", "origin/main")
        result = apply(issue["user"]["id"], data)
        if not result.startswith("Accepted:"):
            return result
        if data.get("dry_run"):
            return result + " (preview only, no changes)"
        git("add", "claims.json", "titles.json", "README.md")
        if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
            return result + " (already up to date)"
        git("commit", "-m", "Apply claim request #%d" % issue["number"])
        if subprocess.run(["git", "push", "origin", "HEAD:main"]).returncode == 0:
            return result
    raise RuntimeError("Could not push changes")


def parse_request(body):
    # Claude Code cloud adds this Markdown attribution outside the JSON.
    text = (body or "").replace("\r\n", "\n").strip()
    footer = "\n---\n_Generated by [Claude Code](https://claude.ai/code)_"
    if text.endswith(footer):
        text = text[:-len(footer)]
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise Reject("Expected a claim.py JSON request.")


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("GITHUB_EVENT_NAME") != "issues":
        raise SystemExit("Run only in the issue workflow on a disposable checkout.")
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        issue = json.load(f)["issue"]
    preview = False
    result = "Error: Check the workflow run and board before retrying."
    try:
        data = parse_request(issue["body"])
        preview = isinstance(data, dict) and data.get("dry_run") is True
        result = process(issue, data)
    except Reject as e:
        result = "Rejected: " + str(e)
    except Review as e:
        result = "Review: " + str(e)
        if preview:
            result += " (preview only, no review queued)"
    finally:
        url = "%s/repos/%s/issues/%d" % (claim.API, claim.REPO, issue["number"])
        claim.http(url + "/comments", claim.token(), "POST", {"body": claim.REQUEST + result})
        if result.startswith(("Accepted:", "Rejected:", "Taken:")) or (preview and result.startswith("Review:")):
            reason = "completed" if result.startswith("Accepted:") else "not_planned"
            claim.http(url, claim.token(), "PATCH", {"state": "closed", "state_reason": reason})


if __name__ == "__main__":
    main()
