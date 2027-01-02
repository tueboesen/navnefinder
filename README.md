# Navnefinder

An **easier way to find a baby name together.** Filter the approved Danish names however you like; click yes/maybe/no. When everybody says yes, it's a match.

![A name to answer, where Freja comes from, how many have been given the name, and how far the group is](docs/screenshots.png)

## How it works

1. **Start a group** and choose whether you are looking for a boy's name, a girl's name or both.
2. **Set the filters**, so you skip the names you wouldn't choose anyway. You can change them at any time.
3. **Invite the others** with a personal link each.
4. **Answer names** whenever you have a minute. A no removes the name for everyone, and names the others liked come to you sooner.
5. **See your progress**, and any matches.

## Highlights

- **All 52,000 approved Danish names**, and what we know about them: where they come from, famous people with the name, how many babies were given it each
  year since 1985, and how many people have it today.
- **Filters** for rare names, the most popular, long ones, or rules you make yourselves.
- **Learns what you like.** The app can learn from your answers, and show more names of that kind.
- **Private.** Your answers are encrypted on your phones, and the server can't read them. No accounts, no ads and no tracking.
- **Works offline**, and synchronises when there is a connection.
- **No lock-in.** Save the whole group to a file at any time, and use it for whatever else you want.
- **Free and open source.** Read the code, change it, or run your own server.

It runs in the browser of any phone and can be put on the home screen. An Android app is being tested.

## What it costs

- **The app is free, and its source code is open.** On your own server it costs nothing, and nothing is left out.
- **Our server, [navne.alyflex.dk](https://navne.alyflex.dk), is in early access:** it's free now, while there are places. Later, starting a group
  there may cost a small one-time fee, which helps pay for running it.

## Try it on your own computer

You need [Docker](https://docs.docker.com/get-docker/):

    git clone https://github.com/tueboesen/navnefinder && cd navnefinder
    docker compose -f compose.example.yml up -d --build

Then open <http://localhost:8080> and start a group. Phones need HTTPS, so read [Running a server](docs/hosting.md) before you let others in.

## Read more

| | |
|---|---|
| [App details](docs/using.md) | everything in the app, and how it chooses the next name |
| [Hosting your own server](docs/hosting.md) | settings, administration and new names |
| [Who can see and do what](docs/access.md) | invitations, encryption, and what it doesn't protect against |
| [Is the app really this source code?](docs/verify.md) | how to check it yourself |
| [Data origin](docs/data.md) | where the data comes from, and how it is rebuilt |
| [How it works inside](docs/technical.md) | synchronising, rules for new versions, the Android app, and the tests |
| [Security](SECURITY.md) | how to tell us about a hole |

## Take part

Found something wrong, or have an idea? [Open an issue](https://github.com/tueboesen/navnefinder/issues/new/choose). You don't need to write code to help:
corrections to names are just as welcome. [CONTRIBUTING.md](CONTRIBUTING.md) tells how, and the
[roadmap](ROADMAP.md) where we are going.

## Licence

The code is free software under the [GNU AGPL](LICENSE), version 3 or later. You may use, change, share and sell it. If you let others use
a version you have changed, also just over the network, they must be able to get its code.
It may also be distributed through app stores: [the permission](APP-STORES.md).

The data belongs to its sources and has terms of its own: [data/LICENSE.md](data/LICENSE.md). The list of names is our own version and not
Familieretshuset's [official list](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/).
