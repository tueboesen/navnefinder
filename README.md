# Navnefinder

**Find a baby name together.** Everyone in the group gets the approved Danish first names one at a time and answers yes, maybe or no.
When everybody says yes, it's a match.

![A name to answer, where Freja comes from, how many have been given the name, and how far the group is](docs/screenshots.png)

## How it works

1. **Start a group** and choose whether you are looking for a boy's name, a girl's name or both.
2. **Set the filters**, so you skip the names you wouldn't choose anyway. You can change them at any time.
3. **Invite the others** with a personal link each.
4. **Answer names** whenever you have a minute. A no removes the name for everyone, and names the others liked come to you sooner.
5. **See your matches**, and how far you have come.

## Highlights

- **All 52,000 approved Danish names**, and what we know about them: where they come from, famous people with the name, how many babies were given it each
  year since 1985, and how many people have it today.
- **Filters** for rare names, the most popular, long ones, or rules you make yourselves.
- **Private.** Your answers are encrypted on your phones, and the server can't read them. No accounts, no ads and no tracking.
- **Works offline**, and synchronises when there is a connection.
- **Yours to keep.** Save the whole group to a file at any time, and go on with it on another server.
- **Free software.** Read the code, change it, or run your own server.

It runs in the browser of any phone and can be put on the home screen. An Android app is being tested.

## Try it on your own computer

You need [Docker](https://docs.docker.com/get-docker/):

    git clone https://github.com/tueboesen/navnefinder && cd navnefinder
    docker compose -f compose.example.yml up -d --build

Then open <http://localhost:8080> and start a group. Phones need HTTPS, so read [Running a server](docs/hosting.md) before you let others in.

## Read more

| | |
|---|---|
| [What it can do](docs/using.md) | everything in the app, and how it chooses the next name |
| [Running a server](docs/hosting.md) | settings, administration and new names |
| [Who can see and do what](docs/access.md) | invitations, encryption, and what it doesn't protect against |
| [Is the app really this source code?](docs/verify.md) | how to check it yourself |
| [The names](docs/data.md) | where the data comes from, and how it is rebuilt |
| [How it works inside](docs/technical.md) | synchronising, rules for new versions, the Android app, and the tests |
| [Security](SECURITY.md) | how to tell us about a hole |

Ideas for later: members suggesting filters to the one who sets them, similar spellings shown together, more name lists than the Danish one,
and origins in both languages for every name.

## Licence

The code is free software under the [GNU AGPL](LICENSE), version 3 or later. You may use, change, share and sell it. If you let others use
a version you have changed, also just over the network, they must be able to get its code.

The data belongs to its sources and has terms of its own: [data/LICENSE.md](data/LICENSE.md). The list of names is our own version and not
Familieretshuset's [official list](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/).
