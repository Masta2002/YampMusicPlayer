#######################################################################
#
#    YAMP - Yet Another Music Player - YampFileList
#    Version 3.3.2 2024-03-08
#    Coded by JohnHenry (c)2013
#    Extended by AlfredENeumann (c)2016-2024
#    Last change: 2025-09-27 by Mr.Servo @OpenATV
#    Support: www.vuplus-support.org, board.newnigma2.to
#
#    This program is free software; you can redistribute it and/or
#    modify it under the terms of the GNU General Public License
#    as published by the Free Software Foundation; either version 2
#    of the License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#######################################################################

from os import listdir, walk
from os.path import basename, dirname, isdir, join, realpath, splitext
from re import compile, escape

from enigma import BT_SCALE, eListboxPythonMultiContent, eServiceCenter, eServiceReference, RT_HALIGN_LEFT, RT_VALIGN_BOTTOM, RT_VALIGN_CENTER, RT_VALIGN_TOP

from Components.config import config
from Components.GUIComponent import GUIComponent
from Components.Harddisk import harddiskmanager
from Components.MenuList import MenuList
from Tools.Directories import fileExists
from Tools.LoadPixmap import LoadPixmap

from . import _
from .myLogger import LOG
from .YampGlobals import EXTENSIONS, MEDIA_EXTENSIONS
from .YampSkin import getSkinFile, YampListSkin


class YampFileList(MenuList):
	def __init__(self, directory, showDirectories=True, showFiles=True, showMountpoints=True, matchingPattern=None, useServiceRef=False, inhibitDirs=None, inhibitMounts=None, enableWrapAround=False, additionalExtensions=None):
		MenuList.__init__(self, [], enableWrapAround, eListboxPythonMultiContent)
		self.additional_extensions = additionalExtensions
		self.mountpoints = []
		self.current_directory = None
		self.current_mountpoint = None
		self.useServiceRef = useServiceRef
		self.showDirectories = showDirectories
		self.showMountpoints = showMountpoints
		self.showFiles = showFiles
		# example: matching .nfi and .ts files: r"^.*\.(nfi|ts)"
		self.matchingPattern = matchingPattern
		self.inhibitDirs = inhibitDirs or []
		self.inhibitMounts = inhibitMounts or []
		self.setItemLayout(((1, 1), (1, 1)), [])
		self.refreshMountpoints()
		self.changeDir(directory)

	def FileEntryComponent(self, name, absolute=None, isDir=False):
		res = [(absolute, isDir)]
		if not config.plugins.yampmusicplayer.fileListIcons.value:
			res.append((eListboxPythonMultiContent.TYPE_TEXT, self.itemPosXno, self.myItemPosY, self.myItemWidthNo, self.myItemHeight, 0, RT_HALIGN_LEFT + self.alignVert, name))
		else:  # with icons
			res.append((eListboxPythonMultiContent.TYPE_TEXT, self.myItemPosX, self.myItemPosY, self.myItemWidth, self.myItemHeight, 0, RT_HALIGN_LEFT + self.alignVert, name))
			png = None
			if isDir:
				png = LoadPixmap(getSkinFile("filelist/dir.png"))
			else:
				extension = name.split('.')
				extension = extension[-1].lower()
				if extension in EXTENSIONS:
					png = LoadPixmap(getSkinFile(f"filelist/{EXTENSIONS[extension]}.png"))
			if png is not None:
				# alphablending is really a performance killer, we should use it only with small graphics
				res.append((eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND, self.iconPosX, self.iconPosY, self.iconSizeX, self.iconSizeY, png, None, None, BT_SCALE))
		return res

	def setItemLayout(self, scale, skinAttributes):
		itemSkin = YampListSkin(scale,
			{"itemFont": "Regular;27", "itemPos": "70,0", "itemSize": "810,45", "itemHeight": "", "itemPosXNoIcon": "20", "itemWidthNoIcon": "860", "itemVAlign": "center", "iconPos": "15,7", "iconSize": "30,30"},
			{"itemFont": "Regular;18", "itemPos": "25,1", "itemSize": "470,22", "itemHeight": "", "itemPosXNoIcon": "25", "itemWidthNoIcon": "520", "itemVAlign": "center", "iconPos": "5,3", "iconSize": "16,16"})
		others = itemSkin.takeAttributes(skinAttributes)
		self.itemFont = itemSkin.getFont("itemFont")
		self.myItemPosX, self.myItemPosY = itemSkin.getPair("itemPos")
		self.myItemWidth, self.myItemHeight = itemSkin.getPair("itemSize")
		if itemSkin.values["itemHeight"]:  # for compatibility with old versions
			self.myItemHeight = itemSkin.getY("itemHeight")
		self.itemPosXno = itemSkin.getX("itemPosXNoIcon")
		self.myItemWidthNo = itemSkin.getX("itemWidthNoIcon")
		self.alignVert = {"top": RT_VALIGN_TOP, "bottom": RT_VALIGN_BOTTOM}.get(itemSkin.values["itemVAlign"].lower(), RT_VALIGN_CENTER)
		self.iconPosX, self.iconPosY = itemSkin.getPair("iconPos")
		self.iconSizeX, self.iconSizeY = itemSkin.getPair("iconSize")
		self.l.setFont(0, self.itemFont)
		self.l.setItemHeight(self.myItemHeight)
		return others

	def applySkin(self, desktop, parent):
		self.skinAttributes = self.setItemLayout(parent.scale, self.skinAttributes)
		self.list = [self.FileEntryComponent(x[1][7], *x[0]) for x in self.list]  # created before the sizes were known
		self.l.setList(self.list)
		return GUIComponent.applySkin(self, desktop, parent)

	def refreshMountpoints(self):
		self.mountpoints = [join(p.mountpoint, "") for p in harddiskmanager.getMountedPartitions()]
		self.mountpoints.sort(reverse=True)

	def getMountpoint(self, file):
		file = join(realpath(file), "")
		for m in self.mountpoints:
			if file.startswith(m):
				return m
		return False

	def getMountpointLink(self, file):
		if realpath(file) == file:
			return self.getMountpoint(file)
		else:
			if file[-1] == "/":
				file = file[:-1]
			mp = self.getMountpoint(file)
			last = file
			file = dirname(file)
			while last != "/" and mp == self.getMountpoint(file):
				last = file
				file = dirname(file)
			return join(last, "")

	@staticmethod
	def readDirectory(directory, additionalExtensions=None):
		directories = []
		files = []
		root = eServiceReference(eServiceReference.idFile, 0, directory)  # a string would be decoded, "%" in the name got lost
		if additionalExtensions:
			root.setName(additionalExtensions)
		services = eServiceCenter.getInstance().list(root)
		service = services.getNext() if services else None
		while service and service.valid():
			if service.flags & service.mustDescent:
				directories.append(service.getPath())
			else:
				files.append(service)
			service = services.getNext()
		return sorted(directories), sorted(files)

	@staticmethod
	def findFiles(directory, extensions, recursive=False, excluded=(), additionalExtensions=None, known=None):  # usable in a thread, no GUI
		known = known or set()  # links can lead back to a directory above
		known.add(realpath(directory))
		directories, files = YampFileList.readDirectory(directory, additionalExtensions)
		if recursive:
			for path in directories:
				if realpath(path) not in known and not basename(dirname(path)).startswith(tuple(excluded)):
					yield from YampFileList.findFiles(path, extensions, recursive, excluded, additionalExtensions, known)
		for service in files:
			if splitext(service.getPath())[1].lower() in extensions:
				yield service

	def getSelection(self):
		if self.l.getCurrentSelection():
			return self.l.getCurrentSelection()[0]
		return []

	def getFileList(self):
		return self.list

	def inParentDirs(self, dir, parents):
		rdir = realpath(dir)
		for p in parents:
			if rdir.startswith(p):
				return True
		return False

	def changeDir(self, directory, select=None):
		self.list = []
		# if we are just entering from the list of mount points:
		if self.current_directory is None:
			self.current_mountpoint = self.getMountpointLink(directory) if directory and self.showMountpoints else None
		self.current_directory = directory
		directories = []
		files = []
		if directory is None and self.showMountpoints:  # present available mountpoints
			for p in harddiskmanager.getMountedPartitions():
				path = join(p.mountpoint, "")
				if path not in self.inhibitMounts and not self.inParentDirs(path, self.inhibitDirs):
					self.list.append(self.FileEntryComponent(name=p.description, absolute=path, isDir=True))
			files = []
			directories = []
		elif directory is None:
			files = []
			directories = []
		elif self.useServiceRef:
			directories, files = self.readDirectory(directory, self.additional_extensions)
		else:
			if fileExists(directory):
				try:
					files = listdir(directory)
				except Exception:
					files = []
				files.sort()
				tmpfiles = files[:]
				for x in tmpfiles:
					if isdir(directory + x):
						directories.append(directory + x + "/")
						files.remove(x)
		if directory is not None and self.showDirectories:
			if directory == self.current_mountpoint and self.showMountpoints:
				self.list.append(self.FileEntryComponent(name="<" + _("List of Storage Devices") + ">", absolute=None, isDir=True))
			elif (directory != "/") and not (self.inhibitMounts and self.getMountpoint(directory) in self.inhibitMounts):
				self.list.append(self.FileEntryComponent(name="<" + _("Parent Directory") + ">", absolute='/'.join(directory.split('/')[:-2]) + '/', isDir=True))
		if self.showDirectories:
			for x in directories:
				if not (self.inhibitMounts and self.getMountpoint(x) in self.inhibitMounts) and not self.inParentDirs(x, self.inhibitDirs):
					name = x.split('/')[-2]
					self.list.append(self.FileEntryComponent(name=name, absolute=x, isDir=True))
		if self.showFiles:
			pattern = compile(self.matchingPattern) if self.matchingPattern else None
			for x in files:
				if self.useServiceRef:
					path = x.getPath()
					name = path.split('/')[-1]
				else:
					path = directory + x
					name = x
				if pattern is None or pattern.search(path):
					self.list.append(self.FileEntryComponent(name=name, absolute=x, isDir=False))
		if self.showMountpoints and len(self.list) == 0:
			self.list.append(self.FileEntryComponent(name=_("nothing connected"), absolute=None, isDir=False))
		self.l.setList(self.list)
		if select is not None:
			paths = [x[0][0].getPath() if isinstance(x[0][0], eServiceReference) else x[0][0] for x in self.list]
			self.moveToIndex(paths.index(select) if select in paths else 0)

	def getCurrentDirectory(self):
		return self.current_directory

	def canDescent(self):
		if self.getSelection():
			return self.getSelection()[1]
		return False

	def descent(self):
		if self.getSelection():
			self.changeDir(self.getSelection()[0], select=self.current_directory)

	def getFilename(self):
		if self.getSelection():
			x = self.getSelection()[0]
			if isinstance(x, eServiceReference):
				x = x.getPath()
			return x or ""
		return ""

	def getServiceRef(self):
		if self.getSelection():
			x = self.getSelection()[0]
			if isinstance(x, eServiceReference):
				return x

	def execBegin(self):
		harddiskmanager.on_partition_list_change.append(self.partitionListChanged)
		self.changeDir(self.current_directory, self.getFilename())

	def execEnd(self):
		harddiskmanager.on_partition_list_change.remove(self.partitionListChanged)

	def refresh(self):
		self.changeDir(self.current_directory, self.getFilename())

	def partitionListChanged(self, action, device):
		self.refreshMountpoints()
		if self.current_directory is None:
			self.refresh()

	def getName(self):
		try:
			index = self.getSelectionIndex()
			try:
				return self.list[index][1][7]
			except Exception:
				return ''
		except Exception as e:
			LOG('YampFileList: getName: EXCEPT: ' + str(e), 'err')
		return ''

	def searchFile(self, choice):
		self.search(choice, "File")

	def searchPath(self, choice):
		self.search(choice, "Path")

	def search(self, choice, mode):
		if choice is not None:
			self.list = []
			pattern = compile(r"(?i)^.*%s.*(%s)$" % (escape(choice), "|".join(escape(x) for x in MEDIA_EXTENSIONS)))
			getCurrDir = self.getCurrentDirectory()
			self.list.append(self.FileEntryComponent(name="<" + _("Parent Directory") + ">", absolute=getCurrDir, isDir=True))
			if getCurrDir:
				for root, folders, files in walk(getCurrDir):
					files.sort()
					for file in files:
						if mode == "Path":
							path = join(root, file)
							if pattern.search(path):
								self.list.append(self.FileEntryComponent(name=file, absolute=eServiceReference(4097, 0, path), isDir=False))
						else:
							if pattern.search(file):
								path = join(root, file)
								self.list.append(self.FileEntryComponent(name=file, absolute=eServiceReference(4097, 0, path), isDir=False))
			self.l.setList(self.list)
			self.moveToIndex(0)

	def __len__(self):
		return len(self.list)
