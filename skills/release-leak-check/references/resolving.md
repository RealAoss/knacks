# Resolving what the scanner reports

Changing files, rewriting history and changing git configuration are the
user's decisions. Propose the fix, explain what it does, and act only on
their go-ahead. History rewriting in particular is destructive: make sure a
backup copy of the repository exists first.

## Secrets (tokens, keys, passwords, private keys, credentials in URLs)

1. Treat the secret as compromised if it was ever pushed, shared, pasted
   into a chat, or stored in a synced folder. Revoke it and issue a new one
   at the service that issued it. This is the only step that restores
   safety; everything below is tidying.
2. Move the value out of the code: an environment variable, a secrets
   manager, or a local file that is listed in `.gitignore`. Commit an
   example file with empty values so others know what to set.
3. If the secret is in history, see "Something is in history" below.

A `secret-assignment` or `sk-key` report is often a false positive (a test
fixture, a hash, an identifier). Check before acting, then add it to the
allow file.

## Emails

Decide whether the address is meant to be public. A project contact address
usually is; a personal address in a test fixture, a log sample or a config
file usually is not. Replace unintended ones with an address at a reserved
example domain such as `someone@example.com`.

## Home paths

`C:\Users\<name>\...`, `/home/<name>/...` and `/Users/<name>/...` reveal an
account name and often a real name. They arrive through absolute paths in
configs, notebooks, logs, tracebacks pasted into docs, lock files and
editor settings. Use relative paths, `~`, or a placeholder such as
`/home/name`. Regenerate lock files and clear notebook outputs rather than
editing them by hand.

## Private IPs and hostnames

These describe an internal network. Replace them with documentation values
(for IPv4, the ranges reserved for documentation by RFC 5737; for names, a
reserved example domain). Version numbers with four parts can look like
addresses; allow-list those.

## .env files

Do not publish them. Add the pattern to `.gitignore`, keep a `.env.example`
with keys and no values, and check history: an `.env` committed once is
still there.

## Large files

Ask whether the file belongs in the repository at all. Build outputs,
datasets, media and archives usually belong in releases or external
storage. Large binaries also hide content the scanner cannot read.

## Missing README or LICENSE

Without a licence, others have no permission to use the code, whatever the
intent. Choosing one is the owner's decision; do not pick it for them
without asking.

## Commit identity

Each commit stores an author and a committer, each with a name and an
email. Check what the history contains:

```
git log --all --format="%an <%ae> | %cn <%ce>" | sort -u
```

For future commits, set the intended identity in the repository:

```
git config user.name  "<public name>"
git config user.email "<public email>"
```

Hosting services usually offer a no-reply address that keeps a personal
address out of commits; see the service's email settings.

Existing commits keep the old identity until history is rewritten.

## Something is in history

Options, from least to most disruptive. All of them change commit hashes,
so they are simple before the first push and painful after others have
cloned.

- **Not pushed yet, history not valuable:** start the public repository
  from a single fresh commit of the cleaned tree. Keep the old repository
  privately.
- **Not pushed yet, history worth keeping:** rewrite it with a history
  filtering tool such as `git filter-repo` (replace text, remove paths, map
  author identities). Then save the history again and rescan.
- **Already pushed:** revoke secrets first. Rewriting and force-pushing
  removes the data from the branch tips, but existing clones, forks and
  cached views may keep it. For personal data, the hosting service's
  support process may be needed.

After any rewrite, run the scan again on a new history file. Check tags and
every branch, not only the default one.

## Things the scanner does not look for

Worth a manual look before publishing:

- names of people, customers or employers in comments, test data and docs;
- internal ticket numbers, URLs of private trackers and chat links;
- notebook outputs, screenshots and sample data files;
- document metadata in office files and PDFs, location data in photos;
- CI configuration that refers to private runners, registries or secrets;
- git submodules and package sources pointing at private locations;
- licences of bundled third-party code and data.
