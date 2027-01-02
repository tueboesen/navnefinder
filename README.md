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

## Get started

The app is free and open source, and it runs in the browser of any phone. An Android app is being tested. Choose where your group should live:

### On our server: the easy way

1. Open **[navne.alyflex.dk](https://navne.alyflex.dk)** and tap **Start a group**.
2. Tap **Get a free start code**.
3. Invite the others. They don't need a code.

Our server is in **early access**: it's free now, while there are places. Later, starting a group there may cost a small one-time fee, which
helps pay for running it.

### On your own server: always free

You get the whole app, and decide everything yourself. With [Docker](https://docs.docker.com/get-docker/), you can try it on your computer:

    git clone https://github.com/tueboesen/navnefinder && cd navnefinder
    docker compose -f compose.example.yml up -d --build

Then open <http://localhost:8080>. Before phones can use it, it needs HTTPS: [Hosting your own server](docs/hosting.md) tells how.

## Read more

- **[What you can do in the app](docs/using.md):** filters of your own, orders, devices, and the other settings
- **[Where the data comes from](docs/data.md):** the sources, and how we build it
- **[Privacy and security](docs/privacy-and-security.md):** what the server can and can't see, and how to check it
- **[Hosting your own server](docs/hosting.md):** setting it up and looking after it
- **[Technical details](docs/technical.md):** the underlying algorithms, how the next name is chosen, synchronising, encryption, and the code

## Take part

Found something wrong, or have an idea? [Open an issue](https://github.com/tueboesen/navnefinder/issues/new/choose). You don't need to write code to help:
corrections to names are just as welcome. [CONTRIBUTING.md](CONTRIBUTING.md) tells how, and the
[roadmap](ROADMAP.md) where we are going.

## Made with AI

Navnefinder is developed with a lot of help from AI (Claude): most of the code, the guides and some of the short texts about names are written by it.
A person decides what the app should do and tries it out, and automatic tests check every change. Still, mistakes can slip through, so
[tell us](https://github.com/tueboesen/navnefinder/issues/new/choose) if you find one.

## Licence

The code is free software under the [GNU AGPL](LICENSE), version 3 or later. You may use, change, share and sell it. If you let others use
a version you have changed, also just over the network, they must be able to get its code.
It may also be distributed through app stores: [the permission](APP-STORES.md).

The data belongs to its sources and has terms of its own: [data/LICENSE.md](data/LICENSE.md). The list of names is our own version and not
Familieretshuset's [official list](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/).
