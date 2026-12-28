#######################################################################
#
# Yamp Lyrics Functions
# Version 3.3.2 2024-02-27
# Coded by AlfredENeumann (c) 2021-2024
# Last change: 2025-09-27 by Mr.Servo @OpenATV
# Support: www.vuplus-support.org, board.newnigma2.to
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 2
# of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
#######################################################################

from os.path import basename, dirname, isfile, join, splitext
from re import compile, sub
from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from Components.config import config
from .YampGlobals import LYRICSS_NO, LYRICSS_MP3, LYRICSS_MP4, LYRICSS_M4A, LYRICSS_FLAC
from .YampCommonFunctions import getSongExtension, getSongFile, isLocalFile, readTags, readTextFile
from .YampStreams import streams
from .myLogger import LOG


TIMESTAMP = compile(r"\[(\d+):(\d+)(?::(\d+))?(?:[.,](\d+))?\]")  # [mm:ss], [mm:ss.xx], [mm:ss.xxx] or [hh:mm:ss.xx]


def getLyricsPrio(source):  # 1 to 4, None: switched off
	settings = config.plugins.yampmusicplayer
	sources = [x.value for x in (settings.prioLyrics1, settings.prioLyrics2, settings.prioLyrics3, settings.prioLyrics4)]
	return sources.index(source) + 1 if source in sources else None


def searchLyricsfromFiles(songFilename, foundPrio):
	prio = getLyricsPrio("lyricsFile")
	if prio is None or foundPrio < prio:  # not wanted or already found with higher priority
		return "", "", foundPrio
	lyricsFileName, lyricsFileNameLong, lyricsFileNameLrc, lyricsFileNameLrcLong = getLyricsFileNames(songFilename)
	for filename in (lyricsFileNameLong, lyricsFileName, lyricsFileNameLrcLong, lyricsFileNameLrc):
		if isfile(filename):
			try:
				lyrics = readTextFile(filename)
				return lyrics, filename, prio if lyrics else foundPrio
			except OSError as e:
				LOG(f"YampLyricsFunctions: searchLyricsfromFiles: {e}", "err")
	return "", "", foundPrio


# get Lyrics from ID3 (mp3, flac, m4a, mp4)
def getLyricsID3(songFilename, foundPrio):
	prio = getLyricsPrio("lyricsID3")
	if prio is None or foundPrio < prio:  # not wanted or already found with higher priority
		return "", LYRICSS_NO, foundPrio
	lyrics = ""
	pixNumLyrics = LYRICSS_NO
	ext = "" if streams.isRemote(songFilename) else getSongExtension(songFilename)
	songFilename = getSongFile(songFilename)
	try:
		if ext == ".mp3":
			lyrics = next((x.text for x in ID3(songFilename).getall("USLT") if x.text), "")
			pixNumLyrics = LYRICSS_MP3
		elif ext in (".m4a", ".mp4"):
			lyrics = MP4(songFilename).get("\xa9lyr", [""])[0]
			pixNumLyrics = LYRICSS_MP4 if ext == ".mp4" else LYRICSS_M4A
		elif ext == ".flac":
			lyrics = FLAC(songFilename).get("lyrics", [""])[0]
			pixNumLyrics = LYRICSS_FLAC
	except Exception as e:  # no tag or a broken one
		LOG(f"YampLyricsFunctions: getLyricsID3: {songFilename}: {e}", "all")
	if not lyrics:
		return "", LYRICSS_NO, foundPrio
	return lyrics.replace("\r\n", "\n").replace("\r", "\n"), pixNumLyrics, prio


def getTimeStamp(milliseconds):
	return "[%02d:%05.2f]" % (milliseconds // 60000, milliseconds % 60000 // 10 / 100)


def textToList(text):  # the time stamps as text and in 1/90000 seconds, the lines without them
	blocks = [(0, [])]  # a line with a time stamp and the lines without one after it
	for line in text.split("\n"):
		stamps = TIMESTAMP.findall(line)
		lineText = TIMESTAMP.sub("", line)
		for first, second, third, fraction in stamps:  # several time stamps: the line is sung several times
			seconds = int(first) * 60 + int(second)
			if third:
				seconds = seconds * 60 + int(third)
			milliseconds = seconds * 1000 + int(fraction[:3].ljust(3, "0"))
			blocks.append((milliseconds, [(milliseconds, lineText)]))
		if not stamps:
			blocks[-1][1].append((0, lineText))
	entries = [y for x in sorted(blocks, key=lambda x: x[0]) for y in x[1]]
	return [getTimeStamp(x[0]) for x in entries], [x[0] * 90 for x in entries], [x[1] for x in entries]


def getLyricsFileNames(songFilepathExt):
	title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = readTags(songFilepathExt)  # so that saved lyrics keep their names
	settings = config.plugins.yampmusicplayer
	directory = settings.lyricsPath.value if settings.useSingleLyricsPath.value or streams.isRemote(songFilepathExt) else dirname(songFilepathExt)
	titleFromFileName = splitext(basename(songFilepathExt))[0] if isLocalFile(songFilepathExt) else sub("[/:]", "_", title)
	artist, album = (sub("[/:]", "_", x).upper() for x in (artist, album))
	name = join(directory, titleFromFileName)
	nameLong = join(directory, f"{artist} - {album} - {titleFromFileName}")
	return f"{name}.txt", f"{nameLong}.txt", f"{name}.lrc", f"{nameLong}.lrc"


def addTimeOffset(milliseconds, tiStampMsec90, tiStamp):
	for i, x in enumerate(tiStampMsec90):
		if x > 0:
			tiStampMsec90[i] = max(900, x + milliseconds * 90)
			tiStamp[i] = getTimeStamp(tiStampMsec90[i] // 90)


def lyricsClean(text):
	text = sub(r"(?im)^\s*\[(?:al|ap|ar|au|by|la|length|offset|re|ti|tool|ve|#)\s*:.*\][ \t]*$", "", text)  # tags of lrc files
	text = sub(r"(?s)<!--.*?-->|<script.*?</script>|</?em\b.*?>", "", text)  # remains of web pages
	return text.strip()  # remove empty lines at beginning / end
