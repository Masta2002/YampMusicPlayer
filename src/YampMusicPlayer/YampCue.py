#######################################################################
#
# YAMP - Yet Another Music Player - cue sheets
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

from os import listdir, stat
from os.path import basename, dirname, isfile, join, splitext
from re import compile

from .myLogger import LOG


class CueTrack:
	"""One title of an audio file, the times are in 1/90000 seconds. End 0: up to the end of the file."""

	def __init__(self, number, filename):
		self.number = number
		self.filename = filename
		self.title = self.artist = self.album = self.albumArtist = self.genre = self.date = ""
		self.start = -1
		self.end = 0


class CueSheets:
	"""The titles of a cue sheet have paths like /music/album.cue#3"""

	TRACK_PATH = compile(r"(?is)^(.+\.cue)#(\d+)$")
	COMMAND = compile(r'^\s*(?:REM\s+)?(\w+)\s+(?:"(.*)"|(.*?))\s*(?:WAVE|MP3|AIFF|BINARY|MOTOROLA|AUDIO|FLAC)?\s*$')
	INDEX = compile(r"^\s*INDEX\s+0*1\s+(\d+):(\d+):(\d+)")
	EXTENSIONS = (".flac", ".wav", ".mp3", ".m4a", ".ogg", ".wma", ".ape", ".wv", ".aac")
	FRAME = 90000 // 75
	MAX_SHEETS = 50

	def __init__(self, readTextFile):
		self.readTextFile = readTextFile
		self.sheets = {}  # path: (time of the file, titles)

	def isTrack(self, path):
		return bool(self.TRACK_PATH.match(path))

	def getSheetPath(self, path):  # "/music/album.cue#3" -> "/music/album.cue"
		match = self.TRACK_PATH.match(path)
		return match.group(1) if match else path

	def getTrack(self, path):  # None: not a title of a cue sheet or the sheet is missing
		match = self.TRACK_PATH.match(path)
		number = int(match.group(2)) if match else 0
		return next((x for x in self.getTracks(match.group(1)) if x.number == number), None) if match else None

	def getTrackPaths(self, sheetPath):
		return [f"{sheetPath}#{x.number}" for x in self.getTracks(sheetPath)]

	def getTracks(self, sheetPath):
		try:
			changed = stat(sheetPath).st_mtime
			known = self.sheets.get(sheetPath)
			if known is None or known[0] != changed:
				if len(self.sheets) >= self.MAX_SHEETS:
					self.sheets.clear()
				known = self.sheets[sheetPath] = (changed, self.parse(sheetPath, self.readTextFile(sheetPath).split("\n")))
			tracks = known[1]
		except OSError as e:
			LOG(f"YampCue: getTracks: {e}", "err")
			tracks = []
		return tracks

	def parse(self, sheetPath, lines):
		album = {}
		tracks = []
		filename = ""
		track = None
		for line in lines:
			index = self.INDEX.match(line)
			if index and track:
				minutes, seconds, frames = (int(x) for x in index.groups())
				track.start = (minutes * 60 + seconds) * 90000 + frames * self.FRAME
				continue
			match = self.COMMAND.match(line)
			if not match:
				continue
			command = match.group(1).upper()
			value = (match.group(2) if match.group(2) is not None else match.group(3)).strip()
			if command == "FILE":
				filename = self.findFile(sheetPath, value)
				if track and track.start < 0:  # some sheets have INDEX 00 of a title in the file before
					track.filename = filename
				else:
					track = None
			elif command == "TRACK":
				number = value.split()[0] if value else ""
				track = CueTrack(int(number) if number.isdigit() else len(tracks) + 1, filename)
				if "MODE" not in line.upper():  # no data tracks
					tracks.append(track)
			elif command in ("TITLE", "PERFORMER", "GENRE", "DATE"):
				if track:
					setattr(track, {"TITLE": "title", "PERFORMER": "artist"}.get(command, command.lower()), value)
				else:
					album.setdefault(command, value)
		return self.complete([x for x in tracks if x.start >= 0], album)

	def complete(self, tracks, album):
		for track, following in zip(tracks, [*tracks[1:], None]):
			if following and following.filename == track.filename:
				track.end = following.start
			track.title = track.title or f"{track.number:02d}"
			track.artist = track.artist or album.get("PERFORMER", "")
			track.album = album.get("TITLE", "")
			track.albumArtist = album.get("PERFORMER", "") or track.artist
			track.genre = track.genre or album.get("GENRE", "")
			track.date = track.date or album.get("DATE", "")
		return [x for x in tracks if not x.end or x.end > x.start]

	def findFile(self, sheetPath, value):  # often the file was converted later: the sheet has .wav, but there is a .flac
		directory = dirname(sheetPath)
		name = value.replace("\\", "/")
		path = join(directory, name)
		if not isfile(path):
			path = join(directory, basename(name))
			try:
				files = {x.lower(): x for x in listdir(directory)}
			except OSError:
				files = {}
			wanted = [basename(name).lower()]
			for stem in (splitext(basename(name))[0], splitext(basename(sheetPath))[0]):
				wanted += [f"{stem.lower()}{x}" for x in self.EXTENSIONS]
			found = next((files[x] for x in wanted if x in files), None)
			path = join(directory, found) if found else path
		return path
