#######################################################################
#
# Yamp Common Functions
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

from datetime import timedelta
from os.path import getsize, splitext, basename
from re import match, split, sub
from requests import get, exceptions
from time import sleep
from unicodedata import combining, normalize
from tinytag import TinyTag
from mutagen import File
from mutagen.easyid3 import EasyID3
from mutagen.easymp4 import EasyMP4
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.oggvorbis import OggVorbis
from twisted.internet.reactor import callFromThread, callInThread

from . import __version__
from .myLogger import LOG
from .YampCue import CueSheets
from .YampStreams import streams

USERAGENT = f"YampMusicPlayer/{__version__} ( https://github.com/oe-alliance-plugins/YampMusicPlayer )"  # MusicBrainz wants a contact


def readTextFile(filename):  # lyrics and playlists made with Windows are often not UTF-8
	with open(filename, "rb") as f:
		data = f.read()
	try:
		text = data.decode("utf-8-sig")
	except UnicodeDecodeError:
		text = data.decode("cp1252", errors="replace")
	return text.replace("\r\n", "\n").replace("\r", "\n")


cueSheets = CueSheets(readTextFile)

def formatLength(seconds):  # "03:45", from one hour on "1:02:03"
	length = str(timedelta(seconds=int(seconds)))
	return length[-5:] if seconds < 3600 else length


def getSongFile(path):  # the audio file of a title, "" if it is not a file of the box
	if streams.isRemote(path):
		return ""
	track = cueSheets.getTrack(path)
	return track.filename if track else path


def isLocalFile(path):  # no title of a cue sheet, media server or radio station
	return not cueSheets.isTrack(path) and not streams.isRemote(path)


def getSongExtension(path):
	return streams.getExtension(path) if streams.isRemote(path) else splitext(getSongFile(path))[1].lower()


class CueFile:  # the tags of the last audio file, all titles of a cue sheet need the same ones
	path = ""
	tags = ()


def readCueTags(path):
	track = cueSheets.getTrack(path)
	if track is None:  # the sheet is missing
		return (basename(path), *["n/a"] * 6, -1, "n/a")
	if CueFile.path != track.filename:
		CueFile.path, CueFile.tags = track.filename, readTags(track.filename)
	title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = CueFile.tags
	seconds = 0
	for x in length.split(":"):
		seconds = seconds * 60 + (int(x) if x.isdigit() else 0)
	seconds = max(0, (track.end or seconds * 90000) - track.start) // 90000
	return track.title, track.album or album, track.genre or genre, track.artist or artist, track.albumArtist or albumartist, track.date or date, formatLength(seconds) if seconds else "n/a", track.number, strBitrate


def readWmaInfos(path):
	title = splitext(basename(path))[0]
	album = genre = artist = albumartist = date = length = bitrate = "n/a"
	tracknr = -1
	try:
		tag = TinyTag.get(path)
		title = tag.title or title
		album = tag.album or album
		genre = tag.genre or genre
		artist = tag.artist or artist
		albumartist = tag.albumartist or artist
		date = str(tag.year or date)
		if tag.duration:
			length = formatLength(tag.duration)
		if tag.bitrate:
			bitrate = f"{round(tag.bitrate, 1)} kBit/s"
		tracknr = int(tag.track or -1)
		discNr = int(tag.disc or 0)
		if discNr > 1 and tracknr > 0:
			tracknr += discNr * 1000
	except Exception as e:
		LOG(f"YampCommonFunctions: readWmaInfos: {path}: EXCEPT {e}", "err")
	return title, album, genre, artist, albumartist, date, length, tracknr, bitrate


def getFileNameInfos(path):
	# "01 - Artist - Title.mp3", "Artist - Album - 01 - Title.mp3" ...
	name, extension = splitext(basename(path))
	if " " not in name:
		name = name.replace("_", " ")
	artist = title = ""
	if extension and not match(r"\d{8} \d{4} - ", name):  # recordings start with date and time
		parts = [x.strip() for x in split(r"\s+[-\u2013]\s+", name)]
		numbers = [i for i, x in enumerate(parts[:-1]) if x.isdigit() and len(x) < 4]
		if numbers and numbers[0] == 0:
			parts = parts[1:]
		elif numbers:
			parts = parts[:1] + parts[numbers[-1] + 1:]
		if len(parts) > 1:
			artist = sub(r"^(0\d{1,2}[.)]?|\d{1,3}[.)])\s+", "", parts[0])
			title = " - ".join(parts[1:])
	return (artist, title) if title and any(x.isalpha() for x in artist) else ("", "")


def readID3Infos(path):
	title, album, genre, artist, albumartist, *others = readTags(path)
	if artist in ("", "n/a") and isLocalFile(path):
		fileArtist, fileTitle = getFileNameInfos(path)
		hasTitle = title != splitext(basename(path))[0]
		if fileArtist and (not hasTitle or isSameName(title, fileTitle)):
			artist = fileArtist
			title = title if hasTitle else fileTitle
			if albumartist in ("", "n/a"):
				albumartist = artist
	return title, album, genre, artist, albumartist, *others


def readTags(path):
	if streams.isRemote(path):
		return streams.getTags(path, formatLength)
	if cueSheets.isTrack(path):
		return readCueTags(path)
	audio = None
	title = ""
	genre = artist = album = date = albumartist = length = strBitrate = "n/a"
	tracknr = -1
	bitrate = 0.0
	if path.lower().endswith(".wma"):
		return readWmaInfos(path)
	elif path.lower().endswith(".mp3"):
		try:
			audio = MP3(path, ID3=EasyID3)
		except Exception:
			audio = None
	elif path.lower().endswith(".flac"):
		try:
			audio = FLAC(path)
			LOG('YampCommonFunctions: readID3Infos: FLAC', 'all')
			try:
				filesize = getsize(path)
				duration = audio.info.length
				if duration > 0:
					bitrate = filesize / duration * 8.0 / 1000.0
			except OSError:
				LOG('YampCommonFunctions: readID3Infos: getFlacBitrate: EXCEPT', 'err')
		except Exception:
			audio = None
	elif path.lower().endswith(".m4a") or path.lower().endswith(".mp4"):
		try:
			audio = EasyMP4(path)  # old method
		except Exception:
			audio = None
			try:
				audio = File(path, easy=True)  # new method
			except Exception:
				audio = None
	elif path.lower().endswith(".ogg"):
		try:
			audio = OggVorbis(path)
		except Exception:
			audio = None
	elif path.lower().endswith(".wav"):
		try:
			audio = File(path)
		except Exception:
			audio = None
	filename = splitext(basename(path))[0]
	if audio is not None:  # a file without tags is False
		try:
			title = audio.get('title', [filename])[0]
		except Exception:
			LOG('YampCommonFunctions: readID3Infos: get title: EXCEPT', 'err')
		try:
			album = audio.get('album', ['n/a'])[0]
		except Exception:
			LOG('YampCommonFunctions: readID3Infos: title: %s: get album: EXCEPT' % (title), 'err')
		try:
			artist = audio.get('artist', ['n/a'])[0]
		except Exception:
			LOG('YampCommonFunctions: readID3Infos: title: %s album: %s: get artist: EXCEPT' % (title, album), 'err')
		try:
			genre = audio.get('genre', ['n/a'])[0]
		except Exception:
			LOG('YampCommonFunctions: readID3Infos: title: %s artist: %s: get genre: EXCEPT' % (title, artist), 'err')
		try:
			albumartist = audio.get('albumartist', [''])[0]
		except Exception as e:
			albumartist = ''
			LOG('YampCommonFunctions: readID3Infos: title: %s album: %s: get albumartist: EXCEPT: %s' % (title, album, str(e)), 'err')
		if albumartist == '':
			albumartist = artist
		try:
			date = audio.get('date', ['n/a'])[0]
		except Exception:
			LOG('YampCommonFunctions: readID3Infos: title: %s artist: %s: get date: EXCEPT' % (title, artist), 'err')
		try:
			tracknr = searchTrackAndDiscNumber(audio)
		except Exception as e:
			LOG('YampCommonFunctions: readID3Infos: filename: %s tracknr: EXCEPT %s' % (filename, str(e)), 'err')
		if bitrate == 0:
			try:
				bitrate = audio.info.bitrate / 1000.0
			except Exception:
				pass
		try:
			length = formatLength(audio.info.length)
		except Exception as e:
			length = "n/a"
			LOG('YampCommonFunctions: readID3Infos: filename: %s length: EXCEPT %s' % (filename, str(e)), 'err')
	else:
		title = filename
	if bitrate > 0.0:
		strBitrate = str(round(bitrate, 1)) + ' kBit/s'
	return title, album, genre, artist, albumartist, date, length, tracknr, strBitrate


def searchTrackAndDiscNumber(audio):
	def getNumber(value):
		return int(value) if value.strip().isdigit() else 0

	tracknr = getNumber(audio.get('tracknumber', [''])[0].split("/")[0]) or -1
	discNr, separator, discTotal = audio.get('discnumber', ['1'])[0].partition("/")  # "3/4"
	discTotal = getNumber(discTotal) or getNumber(audio.get('disctotal', ['0'])[0])
	if discTotal > 1 and tracknr > 0:
		tracknr += getNumber(discNr) * 1000
	return tracknr


def getUrlData(url, filename=None, params=None, headers=None, timeout=(6, 10)):  # runs in the background
	errMsg = ""
	response = None
	for retry in range(3):
		if retry:
			wait = response.headers.get("Retry-After", "") if response is not None else ""
			sleep(min(int(wait), 10) if wait.isdigit() else 2)
		errMsg = ""
		response = None
		try:
			response = get(url, params=params, headers={"User-Agent": USERAGENT} | (headers or {}), timeout=timeout)
			response.raise_for_status()
			if filename:
				with open(filename, "wb") as f:
					f.write(response.content)
		except (exceptions.RequestException, OSError) as e:
			errMsg = str(e) or type(e).__name__
			LOG(f"YampCommonFunctions: getUrlData: {errMsg}", "err")
			if response is None and isinstance(e, exceptions.RequestException) or response is not None and response.status_code in (429, 502, 503, 504):
				continue  # no answer or the server is busy
		break
	return response, errMsg


def loadUrl(screen, url, filename=None, params=None, headers=None, timeout=(6, 10), callback=None, fail=None):
	# Downloads in the background. The callbacks run in the main thread, because Enigma2 must not be used from another one.
	def deliver(response, errMsg):
		if screen.__dict__ and not getattr(screen, "isClosed", False):  # openATV empties a closed screen, OpenViX does not
			if errMsg:
				if fail:
					fail(errMsg)
			elif callback:
				callback(response)

	def download():
		callFromThread(deliver, *getUrlData(url, filename, params, headers, timeout))

	callInThread(download)


def simplifyName(name):
	# for comparing names: lower case, no accents, only letters and digits
	return "".join(x for x in normalize("NFKD", name.casefold()) if x.isalnum() and not combining(x))


def isSameName(name1, name2):
	name1, name2 = simplifyName(name1), simplifyName(name2)
	return bool(name1 and name2) and (name1 in name2 or name2 in name1)
