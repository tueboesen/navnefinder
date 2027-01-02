# Taking part

You are welcome here, also if you don't write code. Danish and English are both fine.

| You want to | Do this |
|---|---|
| ask a question, or just talk | [Discussions](https://github.com/tueboesen/navnefinder/discussions) |
| report something that is wrong or confusing | [open an issue](https://github.com/tueboesen/navnefinder/issues/new/choose) |
| suggest something | see if [somebody already has](https://github.com/tueboesen/navnefinder/issues), and otherwise open an issue |
| report a security problem | **not in an issue**: [report it privately](https://github.com/tueboesen/navnefinder/security/advisories/new) |
| correct a name | open an issue, or correct the article on Wikipedia or Wiktionary that the app links to |
| write about where a name comes from | pick one from [the lists of names that miss a text](https://github.com/tueboesen/navnefinder/labels/names) |
| write code | read on |

**Never share** an invitation link or a recovery code, as they open your group, or a saved group, which has everybody's answers.

## Code

For anything larger than a small correction, **open an issue before you begin**, so you don't spend your evenings on something that doesn't fit.
The [roadmap](ROADMAP.md) tells where we are going, and [good first issues](https://github.com/tueboesen/navnefinder/labels/good%20first%20issue)
are a place to start.

    python3 server.py       # http://localhost:8080, needs only Python 3.10 or newer
    sh tests/all.sh         # every test, in a minute or two. Needs Chrome, and uv or Playwright

[Technical details](docs/technical.md) explains the code. Then make a fork, a branch and a pull request. The tests
also run there, the first time once we have said yes to it.

What we hold on to:

- **Simple on the surface.** Most people just want something that works. What few need is out of the way.
- **People's answers are never lost.** Read the [rules for new versions](docs/technical.md#new-versions-of-the-app-rules-that-keep-answers-safe)
  before changing what is stored or sent.
- **The server can't read names or answers**, and knows as little as possible. No trackers, ads or requests to others.
- **No dependencies** in the server or the pages, and no build step. It keeps the app small and easy to check.
- **Danish and English** both get every text. Write the one you know, and we help with the other.

You may use AI tools, but you must understand what you send and have tried it yourself.

## Licence

What you send in is under the same licence as the rest: the [GNU AGPL](LICENSE), version 3 or later, with
[the permission for app stores](APP-STORES.md), for code, and the terms in [data/LICENSE.md](data/LICENSE.md) for data. You keep the copyright to it. Only send what you have the right to share.

This is a hobby project, so an answer can take some days. Be kind: our [code of conduct](CODE_OF_CONDUCT.md) is short.
