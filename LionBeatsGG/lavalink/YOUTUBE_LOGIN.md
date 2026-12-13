# Linking a YouTube account to LionBeatsGG

> **You normally don't need this.** Since December 2026 LionBeatsGG plays YouTube
> without a Google account. The bot's YouTube auto-fix (`bot/src/youtubeGuard.js`)
> test-plays a few songs every 6 hours. If YouTube breaks, it downloads a newer YouTube
> add-on, restarts Lavalink while nobody is listening, and checks songs play again.
> If nothing works, it goes back to the previous add-on. Its status shows on Nova's
> LionBeatsGG page. To turn it off, put `YOUTUBE_AUTOFIX=false` in `bot/.env`.
>
> Linking an account (below) is only a last resort if YouTube blocks this PC's
> IP address outright. If you do link one, also set `oauth: enabled: true` in
> application.yml.

## Why
YouTube blocks requests from many server and campus IP addresses with
"Sign in to confirm you're not a bot". When that happens, songs show up in search
but fail as soon as they start playing (Spotify links fail too, because they are
played through YouTube).

Linking a Google account gets past this. You only need to do it once; the login is
saved and reused every time Lavalink starts.

## Steps (about 2 minutes)
1. Use a **spare Google account**, not a personal or school one. YouTube can
   restrict accounts that are used by bots.
2. Double-click `youtube-login.bat` in this folder.
3. A browser tab opens at google.com/device. Type the code shown in the window,
   pick the spare account, and click **Allow**.
4. The window says **Linked!** and restarts Lavalink. Music works again.

Music pauses for about 10 seconds while Lavalink restarts.

## Where the login is stored
The refresh token is written to `application-secrets.yml`, which is gitignored.
Don't paste it anywhere else. To unlink, delete the `youtube:` block from that file
and restart LionServices.

## If it stops working later
- Run `youtube-login.bat` again. If the account was signed out, this relinks it.
- Check `logs/spring.log` for lines containing `YoutubeOauth2Handler` or `All clients failed`.
- YouTube changes things often. Check for a newer `youtube-plugin` jar at
  https://github.com/lavalink-devs/youtube-source/releases and replace the one in `plugins/`
  (stop Lavalink first; Windows locks the file while it runs).
