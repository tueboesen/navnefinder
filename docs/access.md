# Access and encryption

How people get into a group, and what the server can see. Built in January 2027 (protocol 2, database version 2). Before that a
group had one code, which let anyone who had it enter as anybody, and the server could read everything.

## In short

- **A person is invited, not a group shared.** The one who invites writes a name and gets a link for that one person. The link works once.
- **Nobody chooses who they are.** The link decides. There is no list of members to pick from and no group code.
- **The phones encrypt, the server stores.** It never gets the key, so it can't read names, answers, filters or what the group is looking for.
- **No accounts, emails or passwords for users.** A phone is logged in by a key it got from the link.

## Who can do what

A group has exactly **one owner**, at first the one who made it. When inviting somebody, the owner chooses whether that person **may invite others**.

| | Owner | Member who may invite | Member | Administrator of the server |
|---|---|---|---|---|
| Change filters and when answers show | yes | sees them | sees them | no |
| Invite new people | yes | yes | no | no |
| Let an invited person invite others | yes | no | no | no |
| Take back an invitation nobody has used | all | own | no | no |
| New link for somebody who has joined | yes | **no** | no | no |
| Remove people, rename them, hand over the group | yes | no | no | no |
| Own answers, order and devices, leave | yes | yes | yes | no |
| Read the group, save a copy, continue in a new group | yes | yes | yes | **no** |
| Delete the whole group | by removing all and leaving | no | no | yes |

A new link for somebody who has joined lets its user in **as that person**. That is why only the owner can make one, and why the person's
other devices are told when it is used. The owner can take the right to invite away again at any time.

An owner who leaves chooses who takes over.

## The keys

| Key | Made by | Who has it | What for |
|---|---|---|---|
| Group key, 256 bits | the owner's phone, when the group starts | every phone in the group | seals all content (AES-256-GCM) |
| Invitation secret, 128 bits | the phone that invites | only in the link, after `#`, which browsers never send to a server | unlocks the group key, and proves the right to use the invitation |
| Device token, 256 bits | the server, when a phone enters | that phone, in a cookie scripts can't read (in the Android app: in the app's own storage); the server keeps a hash | logs the phone in |
| Recovery code, 128 bits | the phone, for each member who wants one | wherever that person saves it: a password manager, or on paper | getting back in when every device is lost |

Two values are derived from an invitation secret (HKDF-SHA-256): a key that locks the group key, and a proof. The server stores
the locked group key and a hash of the proof. So it can check an invitation, but not open it.

## 1. The server

- `ADMIN_PASSWORD` opens `/admin`, which should only be reachable from the administrator's own network. Ten wrong guesses close it for ten minutes.
- The administrator sees each group's number, how many members and answers it has, and when it was made and last used. They can
  delete it and bring it back for 90 days. They can't read it, enter it or let anyone in.
- Who may start groups: everyone, or with `START_CODES=on` those with a **start code** (59 bits), each good for one group. The administrator makes them for
  somebody (30 days), or people fetch one themselves while there are free places (7 days). The server keeps only a hash, and not which group it was for.
  That is also where a payment would fit.

## 2. Starting a group

1. The phone makes the group key.
2. It sends the sealed name, sealed choices and, if needed, the start code.
3. The server makes the group with a random number, which opens nothing, its first member (the owner) and a device token.
4. The owner is asked once to save a recovery code (see 5), and can skip it. Then comes the button **Invite a person**.

## 3. Inviting a person

1. The owner taps **Invite a person**, writes the name, "Ben", and chooses whether Ben may invite others.
2. The phone makes an invitation secret, locks the group key with it, and sends the sealed name, the locked key and the proof, of which the server keeps a hash.
3. The server makes the member "Ben" (waiting) and the invitation. The phone shows ways to pass it on:
   - **Share link**: the phone's own menu, so Messages, Signal, Mail and so on
   - **Show QR code**: for someone in the same room
   - **Copy link**
4. In the list of members Ben shows as *invited, link valid until 8 January*, and **Edit** has *New link* and *Remove*.

The server does not send invitations by email or text message itself: it would then see the secret and could read the group.

## 4. Accepting

1. Ben opens `https://<server>/#invite=<secret>` and sees: "Ann invites you to find a name together. You are Ben." He taps **Continue**.
   Just opening the link uses nothing, so previews in chat apps do no harm.
2. The phone sends the proof. In one step the server checks it, deletes the invitation with the locked key, and logs the phone in as Ben.
3. The phone unlocks the group key and fetches the group. The others are told that Ben has joined.

An invitation **works once and for 7 days**. Afterwards, or when the owner makes a new link, the old one is dead.

**iPhone:** an app on the home screen doesn't share anything with Safari. So on an iPhone the link first offers to put the app on the home
screen and copies itself; the app then has **I have an invitation** to paste it in. Whoever joined in Safari first uses *Add a device* below.

## 5. More devices, new phones, lost phones

| Situation | What to do |
|---|---|
| Another device of my own | On a device that is logged in: Settings → **Add a device** shows a QR code and a link, valid for 15 minutes and once |
| Lost a phone, have another device | Log the lost one out from the other, and add the new one |
| Lost the only device | The **recovery code**, or the owner makes a new link. All answers come back |
| **The owner lost the only device** | The **recovery code**. Without it, control of the group is lost, but nothing in it: see below |

**My devices** in Settings lists them (kind, when added, when last used) with **Log out** and **Log out all others**. That also ends links and a recovery code made on the device, in case somebody else had it. When one is added, the others say so.

**The recovery code** is made by the phone, not chosen by the user: the server keeps something locked with it, and a passphrase people
think of themselves could be guessed from that. It works until a new one is made, and can be sent by mail from the phone. The server never sends
it, since it would then know it. After using it the app suggests logging out other devices and making a new one. While somebody has only one device and no
recovery code, Settings says so; for the owner it is said more clearly.

### When the owner is gone: go on in a new group

Every phone holds the whole group, so **any member** can carry on without the owner:

1. Settings → **Save the group to a file**, then **Leave the group**, which also offers to save it.
2. On the start page, **Load a saved group** makes a new group from the file. Before it is made, you choose who of them you are (and so who
   is in charge), can rename everybody, and can leave people out. Filters, names and **everybody's** answers come along.
3. The others are there as *not joined yet*. The new owner sends each a link, and they are themselves again, with their answers.
4. The old group stays as it is for the others, and is deleted when nobody has used it for 12 months.

The new group can also be on another server.

The file is not encrypted. It holds everybody's answers, also those the group has chosen not to show; everybody in the group has those
on their phone anyway. The older files, with only one person in them, become a group of one.

## 6. Removing someone

1. The owner taps **Remove** and confirms. The server deletes the person's name, answers, devices and invitations,
   also those they made for others.
2. The others' phones delete that person's answers at their next synchronisation.
3. The removed person's phone is told, and deletes everyone else's answers and the group key. It keeps the person's own answers, which can
   be taken to another group.

They can't come back, as there is no code to remember. What they saved or copied to a new group before, they still have: nobody can take that back. Leaving by oneself works the same way.

## What the server can and can't see

| Sealed | Visible |
|---|---|
| Names of people | Group numbers, number of members, who is the owner |
| Which names were answered, how, and when | How many answers each member has, and roughly when they arrive |
| Boy or girl, filters, order, when answers show | That one of these was changed, and when |
| Kind of device | IP address while connected, days a device was used, invitations waiting |

Everything sealed is filled up to fixed sizes, so the length of an answer doesn't tell the name. Each thing is bound to its group and
purpose, and answers and personal settings also to their member, so the server can't pass one answer off as another. Names of people are not
bound to a member number: a dishonest server could swap two.

## Who could still get in

| Who | What happens |
|---|---|
| Someone steals the server's disk or a backup | Finds sealed data and hashes: no names, no answers |
| A curious administrator | The same, plus the visible things above |
| Someone sees Ben's link **before** Ben uses it | Can enter as Ben. Ben's link then fails and the owner sees that "Ben" joined, so it is noticed: remove and invite again |
| Someone sees the link **after** | Nothing, it is used |
| Someone guesses | 128 bits can't be guessed; tries are limited as well |
| A removed person | Has seen what they saw, but gets nothing new. They still know the group key, so it would take them **and** a copy of the server's data to read later answers |
| Somebody who may invite | Can let strangers in, who can then read the group. Everybody sees who invited whom, and the owner can remove them |
| A thief with an unlocked phone | Is that person, until the device is logged out from another one, with the recovery code or by the owner. The owner's own phone is the worst to lose: a second device or a recovery code is what gets control back |
| **The server hands out changed pages** | **This is the limit in a browser:** the server delivers the code that encrypts, so a dishonest or hacked one could deliver code that leaks the key, and nobody would see it. The Android app removes the problem: it brings its code along, and [anyone can check](verify.md) that it is built from this source |

## The Android app

The pages are packed in the app, and only data comes from the server. So the server can't hand out other code, which it can on the web.
They run at `https://appassets.androidplatform.net`, an address Android reserves for this and no website can have. It is the only other
address the server answers (CORS), and only for `/api/`, `/data/` and `/health`.

From there the login is the device token in `Authorization: Bearer`. The server never sets or reads a cookie for that address, and never
reads a token from any other, so neither can be used in place of the other. Nothing is included in Android's backup. Only the app's own
pages are ever shown inside it; links open in the browser.

## Groups from before

1. The owner's phone encrypts the whole group by itself when it opens the new app. The server only accepts it if every member and every answer is there.
2. The owner sends each of the others a **new link**. Until then they can go on answering on their phones.
3. Opening the link brings them back as themselves, with all their answers.
4. The server keeps a readable copy of the database from before the upgrade for 30 days, then deletes it (when no readable group is left).

## For the developer

| Request | Who | |
|---|---|---|
| `POST /api/create` | anyone, with a start code if the server wants one | group, owner, device; also with members who have not joined yet, for continuing a group |
| `POST /api/places` | anyone | whether a start code is needed, and whether there are free places (not how many) |
| `POST /api/signup` | anyone, 3 a day for one address | a free start code |
| `POST /api/bring` | owner | answers of members who have not joined yet, for the same |
| `POST /api/invite` | new people: owner, and members who may. Somebody who has joined: owner. Themselves (device, recovery): everybody | replaces the earlier invitation of the same kind for that person |
| `POST /api/invitation` | proof | the sealed names of the inviter and the invited, and the locked key. Uses nothing |
| `POST /api/accept` | proof | uses it (not the recovery code), logs the phone in |
| `POST /api/member` | owner | rename, hand over the group, give or take the right to invite |
| `POST /api/remove` | owner; who made an invitation nobody has used | remove a member |
| `POST /api/logout` | the member | own devices |
| `POST /api/sync`, `/api/leave` | the member | sealed answers and settings; the list of members and own devices |
| `POST /api/seal` | owner | once, for a group from before |

`/api/invitation` hands out the locked key only to someone with the proof, who can open it anyway. Wrong, used and expired ones get the
same answer. 40 tries in 10 minutes per visitor. Expired invitations are deleted every day.
