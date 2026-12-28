#######################################################################
#
# YAMP - Yet Another Music Player - YampPixmaps
# Version 3.3.1 2024-01-02
# Coded by JohnHenry (c)2013
# Extended by AlfredENeumann (c)2016-2024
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

from os import listdir, rename
from os.path import isdir, join
from random import shuffle
from shutil import copyfile
from enigma import ePicLoad, eTimer
from Components.AVSwitch import AVSwitch
from Components.config import config
from Components.Pixmap import Pixmap
from Tools.LoadPixmap import LoadPixmap
from .YampGlobals import COVER_EXTENSIONS, yampDir
from .myLogger import LOG

# The following class provides methods for showing coverart pictures


class YampCoverArtPixmap(Pixmap):
	def __init__(self):
		Pixmap.__init__(self)
		self.coverArtFilename = ""
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.paintCoverArtPixmapCB)

	def preWidgetRemove(self, instance):  # the callback would keep this object and its pictures in the memory
		self.picload.PictureData.get().remove(self.paintCoverArtPixmapCB)

	def applySkin(self, desktop, screen):
		self.noCoverFile = None
		if self.skinAttributes is not None:
			for (attrib, value) in self.skinAttributes:
				if attrib == "pixmap":
					self.noCoverFile = value
					break
		if self.noCoverFile is None:
			self.noCoverFile = yampDir + "common/no_coverArt.png"
		self.noCoverPixmap = LoadPixmap(self.noCoverFile)
		return Pixmap.applySkin(self, desktop, screen)

	def onShow(self):
		Pixmap.onShow(self)
		sc = AVSwitch().getFramebufferScale()
		# 0=Width 1=Height 2=Aspect 3=use_cache 4=resize_type 5=Background(#AARRGGBB)
		self.picload.setPara((self.instance.size().width(), self.instance.size().height(), sc[0], sc[1], False, 1, "#00000000"))

	def paintCoverArtPixmapCB(self, picInfo=None):
		if not self.instance:
			return
		ptr = self.picload.getData()
		if ptr is not None:
			LOG('YampCoverArtPixmap: paintCoverArtPixmapCB: ptr = ok', 'all')
			self.instance.setPixmap(ptr)
		else:
			try:
				self.instance.setPixmap(self.noCoverPixmap)
				LOG('YampCoverArtPixmap: paintCoverArtPixmapCB: ptr = None -> noCoverPixmap', 'all')
			except Exception:
				LOG('YampCoverArtPixmap: paintCoverArtPixmapCB: ptr = None EXCEPT', 'err')

	def showDefaultCover(self):
		self.coverArtFilename = self.noCoverFile
		self.instance.setPixmap(self.noCoverPixmap)
		self.copyCover()

	def showCoverArt(self, filename):
		LOG('YampCoverArtPixmap: showCoverArt: Start: filename: %s' % (filename), 'all')
		self.coverArtFilename = filename
		self.picload.startDecode(self.coverArtFilename)
		LOG('YampCoverArtPixmap: showCoverArt: after startDecode: filename: %s' % (filename), 'all')
		self.copyCover()
		LOG('YampCoverArtPixmap: showCoverArt: End: filename: %s' % (filename), 'all')

	def getFileName(self):
		return self.coverArtFilename

	def copyCover(self):
		# copy cover to unique location for third party apps
		try:
			copyfile(self.coverArtFilename or join(yampDir, "common/no_coverArt.png"), "/tmp/.cover")
		except OSError as e:
			LOG('YampCoverArtPixmap: copyCover: EXCEPT: %s' % (str(e)), 'err')


# The following class provides methods for showing screen saver slides


class YampScreenSaver(Pixmap):
	def __init__(self):
		Pixmap.__init__(self)
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.finish_decode)
		self.checkDecodeTimer = eTimer()
		self.checkDecodeTimer.callback.append(self.decodeTimerTimout)
		self.decodeFinished = True
		self.slideList = []
		self.slideIndex = self.displayIndex = 9
		self.currPic = []
		self.displayPtr = None
		self.shownow = False

	def preWidgetRemove(self, instance):  # the callbacks would keep this object and its pictures in the memory
		self.checkDecodeTimer.stop()
		self.checkDecodeTimer.callback.remove(self.decodeTimerTimout)
		self.picload.PictureData.get().remove(self.finish_decode)

	def setList(self, slideList, slideIndex, showImmediate):
		self.slideList = slideList
		self.slideIndex = slideIndex
		if self.slideIndex > len(self.slideList) - 1:
			self.slideIndex = len(self.slideList) - 1
		if self.slideIndex < 0:
			self.slideIndex = 0
		self.currPic = []
		self.shownow = showImmediate
		self.displayIndex = self.slideIndex
		# 0=Width 1=Height 2=Aspect 3=use_cache 4=resize_type 5=Background(#AARRGGBB)
		try:
			self.picload.setPara((self.instance.size().width(), self.instance.size().height(), 1, 1, False, 0, "#00222222"))
		except Exception:
			LOG('YampScreenSaver: setList: setPara: EXCEPT', 'err')
		self.decodeFinished = True
		self.displayPtr = None
		if len(self.slideList) > 0:
			self.start_decode()

	def start_decode(self):
		if not self.decodeFinished:
			return
		self.decodeFinished = False
		self.currPic = []
		if not self.slideList:
			self.checkAddSlide()
		try:
			self.picload.startDecode(self.slideList[self.slideIndex])
			self.checkDecodeTimer.start(9000, True)
		except Exception:
			LOG('YampScreenSaver: start decode END: EXCEPT: self.slideIndex: %d ' % (self.slideIndex), 'err')
			self.decodeFinished = True

	def decodeTimerTimout(self):
		LOG('YampScreenSaver: decodeTimerTimout: %s' % (self.slideList[self.slideIndex]), 'err')
		self.removeUndecoded()
		self.showNextPic()

	def removeUndecoded(self):
		self.slideList.pop(self.slideIndex)
		if self.slideIndex >= len(self.slideList):
			self.slideIndex = 0
		self.decodeFinished = True
		if len(self.slideList) < 2:
			self.checkAddSlide()

	def finish_decode(self, picInfo=""):
		self.checkDecodeTimer.stop()
		if self.instance and self.slideList:
			self.checkSlide()
			self.decodeFinished = True
			self.showPic()
		self.decodeFinished = True

	def showPic(self):
		if self.shownow and len(self.currPic):
			self.instance.setPixmap(self.currPic[0])
			self.displayPtr = self.currPic[0]
			self.displayIndex = self.currPic[1]
			self.shownow = False
			self.next()
			self.start_decode()

	def refreshPic(self, test=False):
		if self.displayPtr is not None:
			if not test:
				self.instance.setPixmap(self.displayPtr)
			return 1
		return 0

	def next(self):
		self.slideIndex += 1
		if self.slideIndex > len(self.slideList) - 1:
			self.slideIndex = 0

	def prev(self):
		self.slideIndex -= 1
		if self.slideIndex < 0:
			self.slideIndex = len(self.slideList) - 1

	def showNextPic(self):
		self.shownow = True
		if len(self.currPic):
			self.showPic()
		else:
			self.start_decode()

	def showPrevPic(self):
		self.slideIndex = self.displayIndex
		self.prev()
		self.shownow = True
		self.start_decode()

	def getCurrentSlide(self):
		if len(self.slideList):
			try:
				return self.slideList[self.displayIndex]
			except Exception:
				return ''
		else:
			return ''

	def getShownSlides(self):
		return self.slideList[:self.displayIndex + 1] if self.slideList else []

	def removeSlide(self, slidepath):
		if len(self.slideList) > 1 and slidepath in self.slideList:
			self.showNextPic()
			index = self.slideList.index(slidepath)
			self.slideList.pop(index)
			if index < self.slideIndex:
				self.slideIndex -= 1
			if index < self.displayIndex:
				self.displayIndex -= 1
			if self.currPic and index < self.currPic[1]:
				self.currPic[1] -= 1

	def __len__(self):
		return len(self.slideList)

	def checkAddSlide(self):  # fill up to two pictures, the slideshow needs them
		mode = config.plugins.yampmusicplayer.screenSaverMode.value
		addPaths = [join(yampDir, "saver")] if mode in ("artwork", "custom", "artworkCustom") else []
		if mode == "artwork":
			addPaths.insert(0, join(config.plugins.yampmusicplayer.screenSaverArtworkPath.value, "Default"))
		for addPath in addPaths:
			if len(self.slideList) < 2 and isdir(addPath):
				pictures = [join(addPath, x) for x in listdir(addPath) if x.lower().endswith(COVER_EXTENSIONS)]
				pictures = [x for x in pictures if x not in self.slideList]
				shuffle(pictures)
				self.slideList += pictures[:2 - len(self.slideList)]
		if len(self.slideList) < 2:
			self.slideList.append(join(yampDir, "saverblank/black.png"))

	def checkSlide(self):
		ptr = self.picload.getData()
		if ptr is not None:
			self.currPic = [ptr, self.slideIndex]
			if len(self.slideList) < 2:
				self.checkAddSlide()
		else:
			slide = self.slideList[self.slideIndex]
			LOG('YampScreenSaver: checkSlide: not a picture: %s' % (slide), 'err')
			if slide.startswith(config.plugins.yampmusicplayer.screenSaverArtworkPath.value):  # never rename the pictures of the user
				try:
					rename(slide, slide + '_corrupt')
				except OSError as e:
					LOG('YampScreenSaver: checkSlide: rename: EXCEPT: %s' % (str(e)), 'err')
			self.removeUndecoded()
			self.start_decode()
