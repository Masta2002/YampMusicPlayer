#######################################################################
#
# YAMP - Yet Another Music Player
# Version 3.1.1 2023-07-25
# Coded by JohnHenry (c)2013
# Extended by AlfredENeumann (c)2016-2023
# Last change: 2025-09-27 by Mr.Servo @OpenATV
# Support: www.vuplus-support.org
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

from os import listdir
from os.path import join, dirname, exists

from enigma import eServiceReference

from ServiceReference import ServiceReference

from .myLogger import LOG
from .YampCommonFunctions import cueSheets, readTextFile
from .YampStreams import streams


class YampParsers:
	MOUNTPOINT = "/media"
	OK = 0
	ERROR = 3

	def __init__(self):
		self.list = []
		self.mountpoints = listdir(self.MOUNTPOINT)

	def clear(self):
		del self.list[:]

	def readLines(self, filename):  # None: not readable
		try:
			return [x.strip() for x in readTextFile(filename).split("\n")]
		except OSError:
			return None

	def writeLines(self, filename, lines):
		try:
			with open(filename, "w", encoding="utf-8", errors="surrogateescape") as file:
				file.writelines(f"{x}\n" for x in lines)
			return self.OK
		except OSError as e:
			LOG(f"YampParsers: {filename}: {e}", "err")
			return self.ERROR

	def addService(self, service):
		self.list.append(service)

	def getRef(self, filename, entry):
		if not entry:
			return None
		if streams.isRemote(entry):
			return ServiceReference(eServiceReference(4097, 0, entry))
		path = entry if entry[0] == "/" else join(dirname(filename), entry)
		if not exists(cueSheets.getSheetPath(path)):
			path = self.tryMountpoints(path)
		return path and ServiceReference(eServiceReference(4097, 0, path))

	def tryMountpoints(self, abspath):
		newpath = None
		for p in self.mountpoints:
			x = join(self.MOUNTPOINT, p, abspath[1:])  # ignore leading '/'!
			if exists(cueSheets.getSheetPath(x)):
				newpath = x
				break
		return newpath


class YampParserCue(YampParsers):
	def open(self, filename):
		self.clear()
		for path in cueSheets.getTrackPaths(filename):
			sref = ServiceReference(eServiceReference(4097, 0, path))
			sref.ref.setName(cueSheets.getTrack(path).title)
			self.addService(sref)
		return self.list


class YampParserE2pls(YampParsers):
	def open(self, filename):
		self.clear()
		lines = self.readLines(filename)
		if lines is None:
			return None
		for entry in lines:
			if entry:
				self.addService(ServiceReference(entry))
		return self.list

	def save(self, filename):
		return self.writeLines(filename, [str(x) for x in self.list])


class YampParserM3u(YampParsers):
	def open(self, filename):
		self.clear()
		lines = self.readLines(filename)
		if lines is None:
			return None
		displayname = ""
		for line in lines:
			entry = line if streams.isRemote(line) else line.replace('\\', '/')
			if entry.startswith("#EXTINF:"):
				displayname = line.partition(",")[2]
			elif entry and not entry.startswith("#"):
				sref = self.getRef(filename, entry)
				if sref:
					if displayname:
						sref.ref.setName(displayname)
					self.addService(sref)
				displayname = ""
		return self.list

	def save(self, filename):
		return self.writeLines(filename, ["#EXTM3U", *(f"#EXTINF:-1,{x.ref.getName()}\n{x.ref.getPath()}" for x in self.list)])


class YampParserPls(YampParsers):
	def open(self, filename):
		self.clear()
		lines = self.readLines(filename)
		if lines is None:
			return None
		if lines[0].lower() != "[playlist]":  # M3U with the wrong extension
			return YampParserM3u().open(filename)
		srefs = {}
		for line in lines:
			key, separator, value = line.partition("=")
			if key.startswith("File"):
				entry = value.strip()
				sref = self.getRef(filename, entry if streams.isRemote(entry) else entry.replace('\\', '/'))
				if sref:
					srefs[key[4:]] = sref
					self.addService(sref)
			elif key.startswith("Title") and key[5:] in srefs:  # File1=..., Title1=...
				srefs[key[5:]].ref.setName(value.strip())
		return self.list

	def save(self, filename):
		return self.ERROR
