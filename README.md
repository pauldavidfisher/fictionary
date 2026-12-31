# Fictionary Party

The bluffing dictionary game, played Jackbox-style. Everyone plays on their own phone, and any number of TVs, in any number of houses, show the same game.

- **Phones:** `https://YOUR-SITE/` to join with a 4-letter room code (or scan the QR code on the TV)
- **TVs:** `https://YOUR-SITE/tv` to host a new game or show one that's already running

## How a game works

1. One TV opens `/tv` and picks **Host a new game**. It shows a room code and a QR code.
   (Or someone taps **Start a new game** on their phone. A TV isn't required.)
2. Players join on their phones from anywhere. The first player to join gets a ★ and **runs the game** (the VIP), so have the person running the game night join first. If their phone drops, the ★ waits a minute for them; after that it passes to another player and comes back when they return. The VIP picks the word mode and rounds, then starts.
3. **Other houses:** open `/tv` on that house's TV, choose "Show a game that's already running", and enter the same code. Every TV stays in sync. If you're on a video call, one person reads the definitions aloud.
4. Each round: everyone writes a fake definition on their phone → the TVs list all of them, shuffled with the real one → everyone votes privately → the VIP reveals the bluffs one by one, with the real definition last.

**Scoring** (same as the prototype): 2 points for picking the real definition, 1 point for every player your bluff fools. In *Dasher picks* mode, the dasher scores 3 if nobody finds the real one.

**VIP controls on the phone:** start the game, "Someone knows this word" (swaps it), continue without a player who's gone quiet, open voting, reveal next, next round, play again, and remove a disconnected player.

**Dropped phones:** if a phone locks or loses signal, reopen the page and it rejoins automatically with the same score. On a different phone, joining with the same name takes the old seat back.

## Games and words

**Two games**, chosen in the lobby by the ★ player:
- **Fictionary:** everyone writes a fake definition, then votes for the real one.
- **Guess the Meaning:** everyone guesses what the word means. Each round one player is the **judge** (it rotates); the judge sees the real definition and rates each guess on their phone: **Nailed it** 3 · **Close** 2 · **Right area** 1 · **Miss** 0. Guesses stay anonymous until the scores. If the judge drops out, the ★ player can finish the judging.

**Where words come from:**
- **Word deck:** the game picks an uncommon word from `candidates.txt` (about 12,000 real English words, filtered for rarity) and looks up its real definition in Merriam-Webster as the round needs it. If the dictionary isn't connected or can't find a word, it uses the built-in deck in `words.py`.
- **Dasher / Judge picks:** that player types a word and taps **Look up in Merriam-Webster**, then picks which meaning to use. They can also type a definition themselves.

**Merriam-Webster setup:** get a free key at dictionaryapi.com (Collegiate Dictionary), then in Render add an environment variable `MW_API_KEY` with the key. Never put the key in the code or GitHub.

**Merriam-Webster's terms:** the free key is for non-commercial use, up to 1,000 lookups a day, and their terms don't allow automated or bulk querying. So the game only looks words up as play needs them (a few per round), never in bulk, and doesn't store definitions. When a definition came from Merriam-Webster, the reveal credits "Merriam-Webster's Collegiate® Dictionary". If Fictionary ever becomes a paid product, Merriam-Webster requires a commercial license.

**Rebuilding the word list:** `tools/make_candidates.py` regenerates `candidates.txt` from a public-domain word list, keeping words that are rare (by `wordfreq`) and not guessable from their parts. It makes no dictionary lookups.

## Idiom Fictionary (party game deck)

In the lobby the host picks a **Deck**: *Strange words* (as before) or *Idioms*. The idiom deck has about 250 real but little-known idioms (*make a pig's ear of*, *above the salt*, *send to Coventry*), labelled on screen as idiom, British idiom or American idiom. Players bluff a meaning and vote, exactly like the word game; Guess the Meaning works with idioms too. Meanings come from Wiktionary (credited after the reveal) and are trimmed to the first sense so the real one reads like a bluff. The deck is `idiom_data/fictionary_deck.json`.

## Daily Word (play anytime, share to WhatsApp)

`/daily` is a two-minute game for family group chats. Everyone gets the same strange word each day (it changes at midnight Eastern).

1. **Write a bluff.** Players in a *family club* (any name, e.g. `FISHER`) write a fake definition.
2. **Spot the real one.** Five definitions: the real one, up to three bluffs from club members who already played, and "house" decoys (real definitions of other words), so the first player still has a game.
3. **Score.** 2 points for finding the real one, plus 1 for each club member your bluff fools. Points keep rising as more of the family plays.
4. **Share.** "Share result to WhatsApp" opens WhatsApp with a spoiler-free message and the club link (`/daily/FISHER`). "Invite to club" posts the link for new players.

Leave the club blank to play solo (just pick the real definition). Clubs have no passwords: anyone with the club name can join, so pick something your family will recognise.

The word comes from Merriam-Webster with one lookup per day (the built-in deck if no key is set). Results are kept for 14 days in `DATA_DIR/daily.sqlite3`. On Render this is the 1 GB disk in `render.yaml`; without a disk the day's results are lost whenever the app redeploys.

## Synonym Sprint (daily, 60 seconds)

`/sprint` (or `/sprint/FISHER` for a club): one everyday word a day, with a hint for which meaning ("as in: feeling or displaying no fear"). Players type as many synonyms as they can in 60 seconds and see each answer scored instantly by the Merriam-Webster Collegiate Thesaurus:

| Answer | Points |
|---|---|
| Synonym for today's meaning | 3 🟩 |
| Close word, or a synonym for another meaning | 2 🟨 |
| Related word for another meaning | 1 🟧 |
| Not listed, an opposite, or the word itself | 0 ⬜ |

Plurals, -ed/-ing/-ly endings, hyphens and small typos still match. In a club, each scoring word nobody else in the club found earns +1. Afterwards the page reveals the thesaurus lists and a club board, and "Share result to WhatsApp" sends an emoji grid like `🟩🟩🟨🟩⬜🟩`.

Needs a **Collegiate Thesaurus** key from dictionaryapi.com (separate from the dictionary key) in `MW_THESAURUS_KEY`. Without it the page says it's coming soon. One lookup a day; the day's lists are stored with the day's results and deleted after 14 days. Words come from `sprint_words.txt`.

## Word Bridge (daily, five rounds)

`/bridge` (or `/bridge/FISHER`): each round shows clue words; players type one word that belongs with all of them. Three two-word bridges, one three-word bridge, then the closest word to a single clue. One guess a round, up to 1,000 points each.

Scoring uses meaning vectors for ~30,000 everyday words (ConceptNet Numberbatch, in `bridge_data/`). For each clue every word is ranked by closeness; a guess's closeness to the puzzle is its *weakest* closeness to any clue, so it must fit them all. Points come from where it ranks: the strongest link scores 1,000, the 10th best about 730, the 100th about 460. Unknown words and clue look-alikes don't use up the guess. No API key needed.

A year of puzzles is in `bridge_data/puzzles.json` (made by the scripts in `tools/bridge/`; they repeat after 366 days). Data credits and licence: `bridge_data/LICENSE.md`.

## Finish the Idiom (daily, five sayings)

`/idiom` (or `/idiom/FISHER`): five familiar idioms a day, each with a word or two missing ("Rule of ___"). Players type the ending. The exact words score 1,000 (case, punctuation, a/the and my/your/his don't matter); a spelling slip 900; a *different real idiom* 700 ("break the bank" for "break the ice", shown with its meaning); otherwise up to 600 for closeness in meaning. Showing the meaning as a hint makes that idiom score 70%.

About 1,900 hand-picked, family-friendly idioms from Wiktionary (`idiom_data/`, CC BY-SA, see its LICENSE.md), enough for over a year before repeating. `all_idioms.json` (7,300 idioms) is used to recognise other real idioms. The scripts and hand-picked list are in `tools/idioms/`.

## Daily games on the TV

On the TV page (and the Fire TV / Google TV app), **Today's daily games** shows the four daily games side by side, each with a QR code for phones, plus the family club's scoreboards (no answers). It refreshes every 30 seconds. The TV remembers the club.

## Link previews

Every page has its own preview picture, title and description (see `SHARE_IMAGES` and the `page_meta(...)` calls). Club links read as invitations ("Club FISHER invites you: Word Bridge"). The pictures are 1200×630 JPEGs in `static/img/share-*.jpg`, drawn from the HTML in `tools/share/` with the site fonts; the key content sits in the centre so WhatsApp's square crop still works. After changing a picture, give it a new file name or press "Scrape Again" in Meta's Sharing Debugger, since Facebook and WhatsApp cache previews.

## Run it locally

```bash
cd ~/Downloads/local-repos/fictionary-7
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000/tv on the computer. Phones on the same Wi-Fi can join at `http://YOUR-COMPUTER-IP:5000`.

## Deploy to Render

1. Push this folder to a new GitHub repo (e.g. `pauldavidfisher/fictionary`).
2. In Render: **New → Blueprint**, pick the repo. `render.yaml` sets everything up.
3. Optional: add a custom domain like `fictionary.plumdesignbuild.com` and set `PUBLIC_URL` to it. This keeps the QR code and join links using your domain.

Notes:
- The service must run **one** worker (it's already set). Games live in memory, so a redeploy or restart ends any game in progress. Deploy when nobody's playing.
- On the free plan, the first visit after a quiet spell takes 30 to 60 seconds to wake up. The Starter plan stays awake.
- A game stays open as long as someone has it open (up to a day with no moves) and closes 2 hours after everyone leaves. Any screen still showing a closed game says so.

## Android and Fire TV app

The `android/` folder is one small app for **Android phones and Fire TV**. On a TV it opens the game's TV screen full-screen; on a phone or tablet it opens the player screen. The game itself lives on the website, so game changes show up in the app without reinstalling.

- **On phones:** the Invite button opens Android's share sheet, and game links (the TV's QR code, invite links) open straight in the app once it's installed.
- **On TVs:** keeps the screen awake, works with the remote (☰ reloads), and shows a "Try again" screen if the internet drops.

**How it gets built:** every push that changes `android/` makes GitHub build the app (see the **Actions** tab, about 4 minutes) and publish it as the latest release. You can also start a build by hand: Actions → Build Android and Fire TV app → Run workflow.

**Installing on an Android phone:**
1. In Chrome on the phone, go to `fictionary-d6b2.onrender.com/app`.
2. Chrome may warn that the file could be harmful (it says this for any app from outside the Play Store). Choose **Download anyway**, then **Open**.
3. If asked, allow Chrome to install unknown apps (Settings opens; turn on **Allow from this source**, then go back).
4. Choose **Install**. Fictionary appears with your other apps.

**Installing on a Fire TV** (once per TV):
1. Turn on developer options: Settings → My Fire TV → About → highlight the device name and press the select button 7 times.
2. From the Fire TV app store, install **Downloader** (by AFTVnews).
3. Settings → My Fire TV → Developer options → Install unknown apps → turn on **Downloader**.
4. Open Downloader and enter `fictionary-d6b2.onrender.com/app`, then choose **Install**, then **Open**.

New builds install the same way and update the existing app. iPhones can't install Android apps; on an iPhone, open the game in Safari and use Share → **Add to Home Screen**.

**The repo must be public** so phones and TVs can download the app from GitHub.

**Other details:**
- The game address the app opens is set once, in `android/app/build.gradle` (`gameHost`). Change it there if you move to a custom domain.
- `android/fictionary.keystore` signs every build with the same key so updates install over the old app. `/.well-known/assetlinks.json` on the site lists that key's fingerprint, which is what lets game links open the app. If you publish to Google Play, add Play's signing fingerprint to the `ANDROID_CERT_SHA256` setting in Render.
- `android/store-assets/` has icon and banner art in app-store sizes.

## Link previews and sharing

Both pages carry Open Graph and X (Twitter) card tags, so a shared link shows the Fictionary picture, title and description in iMessage, WhatsApp, Facebook and Messenger, X, LinkedIn, Slack, Discord and Pinterest. Invite links that include a room code (`/?r=KQZB`) preview as "Join my Fictionary game · Room KQZB".

- Preview image: `static/img/share.jpg` (1200×630). Replace it with any image of that size to change the preview.
- Title and description text: `SITE_TITLE` and `SITE_DESC` near the routes in `app.py`.
- Icons for browser tabs and phone home screens are in `static/img/`; `/manifest.webmanifest` lets phones "Add to Home Screen" as a Fictionary app.
- The **Invite someone** button in the phone lobby opens the phone's share sheet with the room's join link.

To check or refresh a preview after changing it, paste the link into the [Facebook Sharing Debugger](https://developers.facebook.com/tools/debug/) (click **Scrape Again**) or the [LinkedIn Post Inspector](https://www.linkedin.com/post-inspector/). Most apps remember a link's preview for a while, so an old preview can stick around for a few days elsewhere.

## Adding words

Edit `words.py`: each row is `("word", "part of speech", "real definition")`. Write definitions in lowercase dictionary style with no ending period, to match how players' bluffs are formatted.

## Files

| File | What it does |
|---|---|
| `app.py` | Server: rooms, game rules, scoring, real-time updates |
| `words.py` | The built-in word deck (used when the dictionary isn't connected) |
| `candidates.txt` | Uncommon words the deck draws from, defined live by Merriam-Webster |
| `dictionary.py` | Merriam-Webster lookups |
- `idiomgame.py`, `idiom_data/`, `templates/idiom.html`, `static/idiom.js`, `tools/idioms/`: Finish the Idiom
- `wordbridge.py`, `bridge_data/`, `templates/bridge.html`, `static/bridge.js`, `tools/bridge/`: Word Bridge
- `sprint.py`, `thesaurus.py`, `sprint_words.txt`, `templates/sprint.html`, `static/sprint.js`: Synonym Sprint
- `daily.py`, `templates/daily.html`, `static/daily.js`, `static/daily.css`: the Daily Word (one word a day, family clubs, WhatsApp sharing)
| `templates/tv.html`, `static/tv.js` | The TV screen |
| `templates/phone.html`, `static/phone.js` | The phone controller |
| `static/common.js`, `static/style.css` | Shared pieces and styling |
| `static/socket.io.min.js` | Real-time client library (bundled so it works without outside servers) |
