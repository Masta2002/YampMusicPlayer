#######################################################################
#
# YAMP - Yet Another Music Player - media servers in the file list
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

from time import monotonic

from twisted.internet import reactor
from twisted.internet.threads import deferToThread

from .myLogger import LOG
from .YampStreams import SERVERS, StreamInfo, streams
from .YampUpnp import FOLDER, MOVIE, MUSIC, discovery


class ServerFolder:
	def __init__(self, server, folderId, name, parent):
		self.server = server
		self.folderId = folderId
		self.name = name
		self.parent = parent


class MediaServers:
	"""Everything that waits for a server runs in a thread, the callbacks run in the main thread."""

	SEARCH_AGAIN = 10  # seconds
	READ_AGAIN = 300
	MAX_TITLES = 5000
	MAX_FOUND = 500

	def __init__(self):
		self.folders = {}  # path: ServerFolder
		self.contents = {}  # path: (time, entries)
		self.serverPaths = []
		self.searching = False
		self.searchTime = 0
		self.changed = None
		self.stopped = False
		reactor.addSystemEventTrigger("before", "shutdown", self.stop)  # enigma2 waits for the threads when it ends

	def stop(self):
		self.stopped = True

	# The list of the servers

	def search(self, changed):  # calls changed() for each new server and at the end
		self.changed = changed
		if not self.searching and (not self.serverPaths or monotonic() - self.searchTime > self.SEARCH_AGAIN):
			self.searching = True
			job = deferToThread(discovery.run, lambda server: reactor.callFromThread(self.found, server))
			job.addCallbacks(lambda count: self.searched(), self.searched)

	def found(self, server):
		path = f"{SERVERS}{server.udn}/0"
		self.folders[path] = ServerFolder(server, "0", server.name, SERVERS)
		if path not in self.serverPaths:
			self.serverPaths.append(path)
			self.serverPaths.sort(key=lambda x: self.folders[x].name.casefold())
			self.changed()

	def searched(self, failure=None):
		if failure:
			LOG(f"YampMediaServers: search: {failure.getErrorMessage()}", "err")
		self.searching = False
		self.searchTime = monotonic()
		self.changed()

	# Folders and titles

	def getName(self, path):
		return self.folders[path].name if path in self.folders else ""

	def getParent(self, path):
		return self.folders[path].parent if path in self.folders else None if path == SERVERS else SERVERS

	def getFullName(self, path):  # "Server / Music / Album"
		names = []
		while path in self.folders:
			names.insert(0, self.folders[path].name)
			path = self.folders[path].parent
		return " / ".join(names)

	def getContent(self, path):  # None: not read yet or too old
		known = self.contents.get(path)
		return known[1] if known and monotonic() - known[0] < self.READ_AGAIN else None

	def run(self, callback, job, *args):  # callback(result, error message)
		def failed(failure):
			LOG(f"YampMediaServers: {failure.getErrorMessage()}", "err")
			callback([], failure.getErrorMessage())

		deferToThread(job, *args).addCallbacks(lambda result: callback(result, ""), failed)

	def load(self, path, callback):  # the folders and the titles as (path, name, is a folder)
		folder = self.folders.get(path)

		def loaded(entries, error):
			result = []
			for entry in entries:
				if entry.kind == FOLDER:
					entryPath = f"{SERVERS}{folder.server.udn}/{entry.entryId}"
					self.folders[entryPath] = ServerFolder(folder.server, entry.entryId, entry.title, path)
					result.append((entryPath, entry.title, True))
			result += [(x.url, x.title, False) for x in self.addTitles(entries)]
			if not error:
				self.contents[path] = (monotonic(), result)
			callback(result, error)

		if folder:
			self.run(loaded, folder.server.folder, folder.folderId)
		else:
			callback([], "")

	def loadTitles(self, path, recursive, callback):  # callback(titles as (path, name), error message)
		folder = self.folders[path]
		if recursive:
			self.run(lambda entries, error: callback(self.getTitles(entries), error), folder.server.collect, folder.folderId, self.isTitle, self.MAX_TITLES, 1, lambda: self.stopped)
		else:
			self.run(lambda entries, error: callback(self.getTitles(entries), error), folder.server.folder, folder.folderId)

	def find(self, path, text, callback):
		folder = self.folders[path]
		self.run(lambda entries, error: callback(self.getTitles(entries), error), folder.server.find, folder.folderId, (MUSIC, MOVIE), text.split(), self.MAX_FOUND, lambda: self.stopped)

	def getTitles(self, entries):
		return [(x.url, x.title) for x in self.addTitles(entries)]

	def isTitle(self, entry):
		return bool(entry.url) and entry.kind in (MUSIC, MOVIE)

	def addTitles(self, entries):  # remember the tags
		titles = [x for x in entries if self.isTitle(x)]
		for entry in titles:
			info = StreamInfo(entry.title)
			info.fromServer = True
			for name in ("title", "artist", "album", "genre", "date", "cover", "kind", "seconds", "bitrate", "trackNumber"):
				setattr(info, name, getattr(entry, name))
			streams.infos[entry.url] = info
		return titles


mediaServers = MediaServers()
