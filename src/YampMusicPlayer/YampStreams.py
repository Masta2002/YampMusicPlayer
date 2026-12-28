#######################################################################
#
# YAMP - Yet Another Music Player - titles that are not files: internet radio and media servers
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

from os.path import splitext
from re import split
from urllib.parse import unquote, urlsplit

SERVERS = "upnp://"  # the list of the media servers, the paths of their folders begin with it


class StreamInfo:
	def __init__(self, name=""):
		self.name = name  # from the playlist, for example the radio station
		self.title = self.artist = self.album = self.genre = self.date = self.cover = self.kind = ""
		self.seconds = self.trackNumber = self.bitrate = 0
		self.fromServer = False


class Streams:
	PROTOCOLS = ("http://", "https://", "udp://", "rtsp://", "rtp://", "mms://")
	PLAYLISTS = (".pls", ".m3u")  # .m3u8 is a stream
	VIDEOS = (".avi", ".divx", ".flv", ".m2ts", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg", ".ts", ".vob", ".wmv")

	def __init__(self):
		self.infos = {}  # address: StreamInfo
		self.addresses = {}  # address of a playlist in the internet: address of the stream in it

	def isRemote(self, path):  # also the folders of the media servers
		return bool(path) and path.startswith((SERVERS, *self.PROTOCOLS))

	def isFolder(self, path):
		return bool(path) and path.startswith(SERVERS)

	def getExtension(self, path):
		return splitext(urlsplit(path).path)[1].lower()

	def isVideo(self, path):
		info = self.infos.get(path)
		return info.kind == "movie" if info and info.kind else self.getExtension(path) in self.VIDEOS

	def isPlaylist(self, path):
		return self.isRemote(path) and self.getExtension(path) in self.PLAYLISTS

	def addName(self, path, name):  # from a saved playlist
		info = self.infos.setdefault(path, StreamInfo())
		if name and not info.name:
			info.name = name

	def getName(self, path):
		info = self.infos.get(path)
		return info and (info.title or info.name) or unquote(urlsplit(path).path.rstrip("/").rpartition("/")[2]) or urlsplit(path).netloc

	def getTags(self, path, formatLength):  # same order as readTags()
		info = self.infos.get(path) or StreamInfo()
		artist = info.artist or "n/a"
		return "" if self.isFolder(path) else self.getName(path), info.album or "n/a", info.genre or "n/a", artist, artist, info.date or "n/a", formatLength(info.seconds) if info.seconds else "n/a", info.trackNumber or -1, f"{info.bitrate} kBit/s" if info.bitrate else "n/a"

	def getCover(self, path):
		return self.infos[path].cover if path in self.infos else ""

	def update(self, path, isLive, title="", artist="", album="", genre="", date=""):  # tags of the stream, returns True if something is new
		info = self.infos.setdefault(path, StreamInfo())
		title, artist, album = (x.strip() for x in (title, artist, album))
		before = (info.title, info.artist, info.album, info.genre, info.date)
		if info.fromServer:
			info.artist = info.artist or artist
			info.album = info.album or album
		elif title.strip(" -"):
			if not artist:  # radio: "Artist - Title"
				parts = split(r"\s+[-\u2013]\s+", title, maxsplit=1)
				if len(parts) == 2 and all(parts):
					artist, title = parts
			info.title, info.artist = title, artist
			info.album = album or (info.name if isLive else "")
		elif isLive:  # news or adverts
			info.title = info.artist = info.album = ""
		info.genre = info.genre or genre.strip()
		info.date = info.date or date.strip()
		return before != (info.title, info.artist, info.album, info.genre, info.date)

	def readAddress(self, path, text):  # the first stream of a playlist from the internet
		address = next((x for x in (y.strip().partition("=")[2] if y.strip().lower().startswith("file") else y.strip() for y in text.splitlines()) if x.startswith(self.PROTOCOLS)), "")
		if address and address != path:
			self.addresses[path] = address
		return address


streams = Streams()
