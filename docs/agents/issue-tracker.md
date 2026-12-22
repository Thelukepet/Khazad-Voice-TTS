# Issue tracker: Gitea

Issues, specs and tickets live in the Gitea repo `luthryth/Khazad-Voice-TTS-2.0`. GitHub is read only: never create,
comment on or close anything there.

## Access

`~/.config/khazad2/gitea.env` holds `GITEA_URL` and `GITEA_TOKEN`. Never print the token or commit it.

```bash
. ~/.config/khazad2/gitea.env
API="$GITEA_URL/api/v1/repos/luthryth/Khazad-Voice-TTS-2.0"
AUTH="Authorization: token $GITEA_TOKEN"
```

## Operations

| What | Call |
|---|---|
| Create an issue | `POST $API/issues` with `title`, `body`, `labels` (label ids) |
| Read an issue and its comments | `GET $API/issues/<n>` and `GET $API/issues/<n>/comments` |
| List open tickets | `GET $API/issues?state=open&type=issues&labels=ready-for-agent&limit=50` |
| Comment | `POST $API/issues/<n>/comments` with `body` |
| Close | `PATCH $API/issues/<n>` with `state: closed` |
| Blocked by | `GET $API/issues/<n>/dependencies` |
| Add a blocker | `POST $API/issues/<n>/dependencies` with `owner`, `repo`, `index` of the blocker |
| Open a pull request | `POST $API/pulls` with `head`, `base` (`2.0`), `title`, `body` |
| Merge | `POST $API/pulls/<n>/merge` with `Do: merge` |

Build JSON with `jq` or Python, not by hand, so quotes and line breaks in the text stay correct.

## Rules

- Spec: one issue labelled `spec`, with the same text in `docs/2.0/SPEC.md`.
- Ticket: one issue labelled `ready-for-agent`. Its first line says `Part of #<spec>`.
- Blocking edges are native Gitea dependencies.
- A ticket can start when every issue it depends on is closed. Take the lowest number first.
- Branch `ticket/<n>-<slug>` from `2.0`, pull request into `2.0`, close the ticket after the merge.
- Pull requests are not a request surface.
