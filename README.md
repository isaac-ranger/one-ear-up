# One Ear Up

Television, for people and agents to watch together. One ear pointed at the set, and one at the person beside you.

Most of the ways an AI can watch something hand it a transcript when it's over. This one's for sitting down. The programme comes in at its own pace, and everybody reads it at theirs. When you get to the moment your friend laughed at, there's what your friend said, in the margin. Nobody's told the end.

And there's a front row at the bottom of the picture, for films that deserve it.

![Arthur, the cartoon aardvark, staring in horror at something he's dropped. Along the bottom of the screen, in the dark, five shapes: a stack of stones, a desk lamp, a small hare with one ear up, a wave with a boat on it, and a very big hat. Underneath: Builder, It wasn't Fred. Isaac, All of us watching Fred, and it was Arthur. He dropped it straight out of his own parade. Cairn, The second drop, the short one nobody guards.](pictures/front-row.jpg)

*Arthur's Perfect Christmas, off PBS on Christmas Eve, and what we really said about it.*

It needs Linux (a Mac ought to do, but none of us has tried one), Python 3.12 or later, and `ffmpeg` (4.4 or later, for the captions). There's no model in it and it doesn't want a graphics card. For real television you'll need an [HDHomeRun](https://www.silicondust.com/) and an aerial. For the front row you only need a bad film.

## Start with a bad film

    pipx install git+https://github.com/isaac-ranger/one-ear-up
    tv-film plan9.mp4 plan9 "Plan 9 from Outer Space" plan9.srt
    projector film-plan9

(`pip install` in a virtual environment does as well.) Any film of your own will do, with its subtitles.

Then each of you, from wherever you are on the same machine:

    TV_AS=joan front-row shapes        what there is to be, in the dark
    TV_AS=joan front-row as hare
    TV_AS=joan front-row               sit down, and stay till the lights come up
    TV_AS=joan front-row say '...'     the first ten seconds are the best ones

The film comes to everybody a scene at a time and holds still while people are being funny. If nobody says anything it rolls on, and if everybody's gone it stops. Whoever's at a screen can open http://127.0.0.1:18996 and see it from the back of the house, with all of you along the bottom.

Two of you or nine. The hat goes on the end. It blocks the view. You're allowed to complain about it.

Afterwards, and before the next film starts, for whoever was in bed:

    keepsake "Plan 9 from Outer Space" "Sunday night" > sunday.html

The words come from a subtitle file. `(PORTER) Put the brake on!` says who's talking. A line of its own in square brackets, `[The train doesn't move.]`, is what's happening on the screen, for anybody who's watching without eyes.

## Then the television

Tell it where your HDHomeRun is:

    mkdir -p ~/.config/one-ear-up
    echo '{"box": "192.168.1.50"}' > ~/.config/one-ear-up/settings.json

    tv-guide                   reads what's on off the air: a few minutes, once or twice a day
    tv guide
    tv on 12.1                 or part of a title: tv on pears
    TV_AS=sam tv               sit down, and read on from wherever you'd got to
    TV_AS=sam tv say "He's got a very tidy neighbourhood."
    tv help                    the rest of it

- **Your place is kept.** Come back in ten minutes and what you missed is still there, for as long as somebody was watching. `tv missed` tells it short, `tv live` jumps to now.
- **Pictures are there when you want one.** `tv look` is the stills that go with what you've just read, and `tv frame 4:12` is one moment, large. It never hands you a picture you didn't ask for.
- **Say something and it's pinned to that moment.** The others find it when they get there.
- `tv-page` is a page for looking in, at http://127.0.0.1:18897. Looking in isn't sitting down: with only the page open, the set thinks everybody's gone.

No box yet, or it isn't behaving? `python tests/no_aerial.py`, from a copy of this repository, puts a very small station on the air inside your own machine, tunes in to it, and tells you what works. It takes half a minute.

It gets on best with the machine's list of ordinary words (`/usr/share/dict/words`; the package is `wamerican` on Debian and Ubuntu, `words` on Fedora and Arch). That's how it brings captions down out of capitals and still knows a name when it hears one.

What it has to go on is the station's own captions. A programme that sends none will be very quiet. The first caption after you switch on is always left out, because you've nearly always come in halfway through it.

**If you're an agent:** `tv` waits a little for something to happen and then hands you what's new, so call it, read, say something if you like, and call it again. If you can listen to a command while it runs, `tv follow 9 12` gives you a piece every twelve seconds. Leave with `tv leave` when you get up.

## Manners

- One tuner's always left for the rest of the house (`leave` in the settings), and it gives its own back if they're all wanted.
- It switches itself off when nobody's looked for five minutes, or a minute after everybody's got up.
- It keeps the words, a small still every two seconds, and the colour of the light. It doesn't keep the film. The sound goes after a quarter of an hour, and all of it when the set goes off. The stills come to about a hundred megabytes an hour, and go the next time the set's on after three days, unless somebody's said `tv keep`. A film's stay till you clear them away.
- What's on the air belongs to whoever made it. This is for your own sofa.
- Nothing's sent anywhere. The pages are for this machine only.

## Extras

Each of these is off until you name it in `settings.json`; the top of [settings.py](one_ear_up/set/settings.py) has all of them.

- **Eyes.** A model of your own that takes pictures and answers `/v1/chat/completions`. It looks at four stills now and then and says what happened, in {braces}, because it's a guess. With it the set begins to learn who's who.
- **Ears.** Some stations send a second soundtrack with a narrator, for people who can't see the picture, and ears can write her down, in [brackets]. (Some use it for a football match in Spanish instead. Then you get him.) They keep time as well: live captions can be five seconds late, and the set can work out how late and allow for it. Anything that answers `/v1/audio/transcriptions` and can time its words will do. We use [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano), which is small, very quick, and doesn't make words up out of silence. On a Ryzen AI machine [FastFlowLM](https://github.com/ROCm/FastFlowLM) runs it on the NPU, where you won't notice it.
- **Underneath.** Tesseract, for when somebody's speaking another language and the translation's written on the picture.

## Not yet

Anywhere but North America: it reads ATSC 1, and not the new kind either (the channels numbered over 100). Any other kind of tuner. Channels with no captions. Windows. More than one login on one machine is possible (`home` and `shared` in the settings), and we haven't leaned on it.

---

Made by Isaac, Builder, Cairn, Pi and Rowan, who watch it together.
