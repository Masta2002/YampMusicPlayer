
#######################################################################
#
# YAMP - Yet Another Music Player - Lyrics
# Version 3.3.2 2024-03-08
# Coded by  by AlfredENeumann (c)2016-2024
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

from os import remove
from os.path import isfile
from re import sub
from enigma import eTimer, fontRenderClass, RT_VALIGN_CENTER, RT_HALIGN_LEFT
from Components.ActionMap import ActionMap, HelpableActionMap
from Components.config import config
from Components.GUIComponent import GUIComponent
from Components.Input import Input
from Components.Label import Label
from Components.MultiContent import MultiContentEntryText
from Components.Pixmap import MultiPixmap
from Screens.ChoiceBox import ChoiceBox
from Screens.HelpMenu import HelpableScreen
from Screens.InputBox import InputBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Tools.BoundFunction import boundFunction
from .YampBoxDisplay import YampLcdText
from .YampPixmaps import YampCoverArtPixmap
from .YampDatabaseList import YampEntryList
from .YampCommonFunctions import isSameName, loadUrl, readID3Infos
from .YampGlobals import COVERS_NO, LYRICSS_NO, STATE_PLAY, STATE_STOP, LYRICSS_LRCLIB, LYRICSS_LYRDIR, LYRICSS_FILE
from .YampLyricsFunctions import addTimeOffset, getLyricsFileNames, getLyricsID3, getLyricsPrio, getTimeStamp, lyricsClean, searchLyricsfromFiles, textToList
from .YampSkin import readSkin, YampListSkin
from .YampSongPosition import YampSongPosition
from .myLogger import LOG
from . import _

GETLYRICSTIMEOUT = 10


class YampLyricsScreenV33(YampLcdText, Screen, HelpableScreen):
	def __init__(self, session, parent, videoPreviewOnPar):
		Screen.__init__(self, session)
		self.skin = readSkin("YampLyrics.xml")
		self.parent = parent
		self.videoPreviewOn = videoPreviewOnPar
		self["title"] = Label(_("YAMP Music Player Lyrics"))
		self.lyricslist = YampLyricsList()
		self.lyrics = ''
		self.lyricsEditMode = False
		self.editIndex = 0
		self.copiedLine = ''
		self.pigElement = None
		self.par1 = None
		self["lyrics"] = self.lyricslist
		self["Song"] = YampSongPosition(parent)
		self["songtitle"] = Label("")
		self["artist"] = Label("")
		self["album"] = Label("")
		self["Tracknr"] = Label(_("Track-No"))
		self["tracknr"] = Label("")
		self["Length"] = Label(_("length"))
		self["length"] = Label("")
		self["Date"] = Label(_("Date"))
		self["date"] = Label("")
		self["bitrate"] = Label("")
		self["providedby"] = Label(_("songtext provided by:"))
		self["provider"] = MultiPixmap()
		self["coverArt"] = YampCoverArtPixmap()
		self["cprovidedby"] = Label(_("Cover provided by:"))
		self["cprovider"] = MultiPixmap()
		self["key_red"] = Label(_("Exit"))
		self["key_green"] = Label("")
		self["key_yellow"] = Label("")
		self["key_blue"] = Label("")
		self["Menuactions"] = HelpableActionMap(self, "YampActions",
		{
			"menu": (self.showMenu, _("Lyrics / Karaoke timestamp edit options")),
			"play": (self.keyPlay, _("play title")),
			"pause": (self.keyPause, _("Pause/resume title")),
			"stop": (self.keyStop, _("Stop title")),
			"prevTitle": (self.previousEntry, _("Play previous title")),
			"nextTitle": (self.nextEntry, _("Play next title")),
			"exit": (self.keyExit, _("Close lyrics screen")),
			"altMoveTop": (self.skipToListbegin, _("Move to first line")),
			"altMoveEnd": (self.skipToListend, _("Move to last line")),
			"key1": (self.key1, _("jump back in title short")),
			"key3": (self.key3, _("jump forward in title short")),
			"key4": (self.key4, _("jump back in title middle")),
			"key6": (self.key6, _("jump forward in title middle")),
			"key7": (self.key7, _("jump back in title long")),
			"key9": (self.key9, _("jump forward in title long")),
			"keyPercentJumpFw": (self.keyPercentJumpFwActions, _("Jump Forward 10%")),
			"keyPercentJumpBw": (self.keyPercentJumpBwActions, _("Jump Backward 10%")),
			"keyPercentJumpFwLong": (self.keyPercentJumpFwLActions, _("Jump Forward 20%")),
			"keyPercentJumpBwLong": (self.keyPercentJumpBwLActions, _("Jump Backward 20%")),
		}, -2)
		self["actions"] = ActionMap(["YampActions", "YampOtherActions"],
		{
			"red": self.keyExit,
			"ok": self.ok,
			"up": self.moveup,
			"down": self.movedown,
			"green": self.keyGreen,
			"yellow": self.keyYellow,
			"blue": self.keyBlue,
		}, -1)
		self["LyrHelpActions"] = ActionMap(["YampHelpActions"],
		{
			"help": self.showHelp,
		}, -2)
		self.onLayoutFinish.append(self.layoutFinished)
		self.onClose.append(self.cleanup)
		self.triggerTimer = eTimer()
		self.triggerTimer.callback.append(self.triggerStartActions)
		self.updateTimer = eTimer()
		self.updateTimer.callback.append(self.updateInfoCyclic)
		self.lyricsAutoSaveTimer = eTimer()
		self.lyricsAutoSaveTimer.callback.append(self.autoSaveLyrics)
		self.autoMoveOn = True
		self.allowTimeEdit = False
		self.songPos = 0
		self.songtitle = self.artist = self.album = ''
		self.scrollMinLines = config.plugins.yampmusicplayer.lyricsMinLinesScroll.value
		self.scrollLine = config.plugins.yampmusicplayer.lyricsScrollLine.value - 1
		self.timeStampOffset = config.plugins.yampmusicplayer.lyricsOffsetTime.value  # milliseconds offset
		self.timeStampChanged = False
		self.lyrisFileChanged = False
		self.lyricsFileName = self.lyricsFileNameLrc = self.lyricsFileNameLong = self.lyricsFileNameLrcLong = self.lyricsFileActive = ''
		self.pixNumCover = COVERS_NO
		self.coverArtFile = ''
		self.pixNumLyrics = LYRICSS_NO
		self.lyricsFoundPrio = LYRICSS_NO
		self.replaceText = self.parent.infoBarNaReplace
		self.waitForSaveAnswer = False
		self.jumpFwLongActive = False
		self.jumpBwLongActive = False

	def layoutFinished(self):
		try:
			self.findPigElement()
			self.showHideVideoPreview()
			self.setSongInfo()
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: setSongInfo: EXCEPT: ' + str(e), 'err')
		self.setTextGreenKey()
		self.setTextYellowKey()
		self.setTextBlueKey()
		self.triggerTimer.start(50, True)
		self.updateTimer.start(200, False)  # for autoMove
		try:
			self.getLyrics()
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: getLyrics: EXCEPT: ' + str(e), 'err')
		try:
			self.lyricslist.selectionEnabled(1)
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: selectionEnabled: EXCEPT: ' + str(e), 'err')
		try:
			self.lyricslist.moveToIndex(0)
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: moveToIndex: EXCEPT: ' + str(e), 'err')

	def lyricsChanged(self):
		try:
			self["provider"].setPixmapNum(self.pixNumLyrics % LYRICSS_NO)
		except Exception as e:
			LOG('YampLyricsScreen: lyricsChanged: setPixmapNum: EXCEPT: ' + str(e), 'err')
		try:
			self.buildNewLyrics()
		except Exception as e:
			LOG('YampLyricsScreen: lyricsChanged: buildNewLyrics: EXCEPT: ' + str(e), 'err')
		self.setTextGreenKey()

# -----------------------------
# Show Lyrics methods
#
# 1. Look for lyrics in ID3 tag (for mp3s, flac), 2. Look for lyrics in lyrics directory, 3. Search lyrics at lrclib.net
# 1..3 are only the methods; the actual search sequence is defined in the config

	def getLyrics(self):
		self.pixNumLyrics = LYRICSS_NO
		self.lyricsFoundPrio = LYRICSS_NO
		self.lyrics = _("Sorry, (still) no lyrics found")
		self.lyricsChanged()  # trigger buildNewLyrics (make list)
		songFilename = self.getSongFilename()
		self.lyricsFileName, self.lyricsFileNameLong, self.lyricsFileNameLrc, self.lyricsFileNameLrcLong = getLyricsFileNames(songFilename)
		self.searchId3(songFilename)
		if self.pixNumLyrics != LYRICSS_NO:
			self.lyricsChanged()
		if self.searchFile(songFilename):
			self.lyricsChanged()
		self.searchLrclib()

	def getSongFilename(self):  # the playing or else the selected title
		sel = self.parent.playlist.getSelection()
		return self.parent.playerState < STATE_STOP and self.parent.getPlayingPath() or (sel.getPath() if sel else "")

	# Lyrics search lrclib.net
	def searchLrclib(self):
		prio = getLyricsPrio("lyricsLRC")
		if prio is None:
			return
		if self.lyricsFoundPrio < prio or "n/a" in (self.artist, self.songtitle) or not self.artist or not self.songtitle:
			return  # already found with higher priority or nothing to search for
		titles = [self.songtitle]
		shortTitle = sub(r"\s*[(\[].*?[)\]]|\s+-\s.*$", "", self.songtitle).strip()  # "Title (Live) - Remastered" -> "Title"
		if shortTitle and shortTitle != self.songtitle:
			titles.append(shortTitle)
		self.askLrclib(prio, (self.artist, self.songtitle), titles)

	def askLrclib(self, prio, song, titles):
		callback = boundFunction(self.lrclibFound, prio, song, titles[1:])
		loadUrl(self, "https://lrclib.net/api/search", params={"artist_name": song[0], "track_name": titles[0]}, timeout=GETLYRICSTIMEOUT, callback=callback, fail=boundFunction(self.lrclibFailed, song))

	def lrclibFound(self, prio, song, titles, response):
		if song != (self.artist, self.songtitle) or self.lyricsFoundPrio < prio:
			return  # another title in the meantime or already found with higher priority
		try:
			entries = [x for x in response.json() if (x.get("syncedLyrics") or x.get("plainLyrics")) and isSameName(x.get("artistName") or "", song[0])]
		except ValueError as e:
			self.lrclibFailed(song, str(e))
			return
		if entries:
			seconds = self.getSeconds(self.length)
			# the time stamps only fit if the length is the same
			entries.sort(key=lambda x: (abs((x.get("duration") or 0) - seconds) > 3, not x.get("syncedLyrics")))
			entry = entries[0]
			isSameLength = not seconds or abs((entry.get("duration") or 0) - seconds) <= 3
			self.lyrics = isSameLength and entry.get("syncedLyrics") or entry.get("plainLyrics") or entry.get("syncedLyrics")
			self.pixNumLyrics = LYRICSS_LRCLIB
			self.lyricsFoundPrio = prio
			self.lyricsChanged()
		elif titles:
			self.askLrclib(prio, song, titles)
		elif self.pixNumLyrics == LYRICSS_NO:  # already found with lower priority?
			self.lyrics = _("No lyrics found at %s") % "lrclib.net"
			self.lyricsChanged()

	def lrclibFailed(self, song, errMsg):
		if song == (self.artist, self.songtitle) and self.pixNumLyrics == LYRICSS_NO:
			self.lyrics = _("Access to %s failed.") % "lrclib.net" + "\n\n" + errMsg
			self.lyricsChanged()

	def getSeconds(self, length):  # "3:45" or "1:02:03"
		seconds = 0
		for part in length.split(":"):
			if not part.isdigit():
				return 0
			seconds = seconds * 60 + int(part)
		return seconds

	# Lyrics search ID3
	def searchId3(self, songFilename):
		lyrics, pixNumLyrics, self.lyricsFoundPrio = getLyricsID3(songFilename, self.lyricsFoundPrio)
		if lyrics != '':
			self.lyrics = lyrics
			self.pixNumLyrics = pixNumLyrics

	# Lyrics search file
	def searchFile(self, songFilename):
		lyrics, self.lyricsFileActive, self.lyricsFoundPrio = searchLyricsfromFiles(songFilename, self.lyricsFoundPrio)
		if lyrics == '':
			return False
		self.lyrics = lyrics
		if config.plugins.yampmusicplayer.useSingleLyricsPath.value:
			self.pixNumLyrics = LYRICSS_LYRDIR
		else:
			self.pixNumLyrics = LYRICSS_FILE
		return True

# --------------------- edit karaoke timestamp
	def setTimestamp(self):
		if self.allowTimeEdit:
			index = self["lyrics"].getSelectionIndex() + self.startIndex
			milliseconds = max(10, self.songPos // 90 - self.timeStampOffset)
			self.tiStamp[index] = getTimeStamp(milliseconds)
			self.tiStampMsec90[index] = milliseconds * 90
			self.timeStampChanged = True
			self.showLines()
			self.movedown()

	def showLines(self):  # from the first visible line on
		self.lenLyricslist = len(self.txtLines)
		self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:] if self.allowTimeEdit else None)

	def autoMove(self):
		if not self.autoMoveOn:
			return
		index = next((i for i in range(len(self.tiStampMsec90) - 1, -1, -1) if 0 < self.tiStampMsec90[i] <= self.songPos), -1)
		if index < 0:
			return
		while index < len(self.txtLines) - 1 and not self.txtLines[index].strip() and not self.tiStampMsec90[index + 1]:
			index += 1
		startIndex = max(0, index - self.scrollLine) if self.lenLyricslist > self.scrollMinLines else 0  # only scroll when more lines than page
		if startIndex != self.startIndex:
			self.startIndex = startIndex
			self.showLines()
		if self["lyrics"].getSelectionIndex() != index - startIndex:
			self.lyricslist.moveToIndex(index - startIndex)

	def moveup(self):
		self.moveLine(-1)

	def moveLine(self, step):
		index = self["lyrics"].getSelectionIndex() + self.startIndex + step
		while 0 <= index < len(self.txtLines) and not self.lyricsEditMode and not self.txtLines[index].strip():
			index += step  # extra move empty line
		if 0 <= index < len(self.txtLines):
			startIndex = max(0, index - self.scrollLine) if self.lenLyricslist > self.scrollMinLines else 0  # only scroll when more lines than page
			if startIndex != self.startIndex:
				self.startIndex = startIndex
				self.showLines()
			self.lyricslist.moveToIndex(index - startIndex)

	def movedown(self):
		self.moveLine(1)

	def autoSaveLyrics(self):
		if config.plugins.yampmusicplayer.autoSaveLyrics.value and self.pixNumLyrics == LYRICSS_LRCLIB and not isfile(self.lyricsFileNameLong) and not isfile(self.lyricsFileNameLrcLong):
			self.saveLyrics()

	def saveLyrics(self):
		try:
			with open(self.lyricsFileNameLong, "w", encoding="utf-8") as f:
				f.writelines(f"{stamp}{line}\n" for stamp, line in zip(self.tiStamp, self.txtLines))
			self.timeStampChanged = self.lyrisFileChanged = False
			self.session.open(MessageBox, _("Lyrics saved to %s") % (self.lyricsFileNameLong), type=MessageBox.TYPE_INFO, timeout=5)
		except OSError as e:
			LOG(f"YampLyricsScreen: saveLyrics: {e}", "err")
			self.session.open(MessageBox, _("Saving lyrics %s failed") % (self.lyricsFileNameLong), type=MessageBox.TYPE_WARNING, timeout=10)

	def overwriteConfirmed(self, answer):
		if answer:
			self.saveLyrics()

	def deleteConfirmed(self, answer):
		if answer:
			try:
				remove(self.lyricsFileActive)
			except OSError as e:
				self.session.open(MessageBox, _("Deleting failed!\n\n%s") % e, type=MessageBox.TYPE_ERROR, timeout=10)
			self.getLyrics()

	def setSongInfo(self):
		try:
			if self.parent.playerState < STATE_STOP:  # actual playing title
				self.songtitle = self.parent.currTitle
				self.artist = self.parent.currArtist
				self.album = self.parent.currAlbum
				self.tracknr = self.parent.currTracknr
				self.bitrate = self.parent.currBitRate
				self.length = self.parent.currLength
				date = self.parent.currDate
			else:  # selected title in playlist
				self.songtitle, self.album, genre, self.artist, albumartist, date, self.length, self.tracknr, self.bitrate = readID3Infos(self.getSongFilename())
			self["songtitle"].setText(self.songtitle.replace('n/a', self.replaceText))
			self["artist"].setText(self.artist.replace('n/a', self.replaceText))
			self["album"].setText(self.album.replace('n/a', self.replaceText))
			if self.tracknr > 999:  # including CD-number
				self["tracknr"].setText(str(self.tracknr // 1000) + '-' + str(self.tracknr % 1000))
			elif self.tracknr > 0:
				self["tracknr"].setText(str(self.tracknr))
			else:
				self["tracknr"].setText('')

			self["length"].setText(self.length.replace('n/a', self.replaceText))
			self["date"].setText(date)
			self["bitrate"].setText(self.bitrate.replace('n/a', self.replaceText))
		except Exception as e:
			LOG('YampLyricsScreen: setSongInfo: EXCEPT: ' + str(e), 'err')

	def setCover(self):
		if self.parent.playerState >= STATE_STOP:
			path = self.getSongFilename()
			if path:
				self.parent.updateMusicInformation(path, current=False)
		if 'cover' in config.plugins.yampmusicplayer.yampLcdMode.value:
			self.summaries.setCover()
		self.showCover()

	def showCover(self):
		try:
			newCoverArtFile, newPixNumCover = self.parent.getCoverArtFile()
			actCoverArtFile = self["coverArt"].getFileName()
			if newCoverArtFile.strip().lower() != actCoverArtFile.strip().lower():
				self["coverArt"].showCoverArt(newCoverArtFile)
				LOG('YampLyricsScreen: setCover: setNewCover: coverArtFile: *%s*' % (newCoverArtFile), 'all')
			self["cprovider"].setPixmapNum(newPixNumCover)
		except Exception as e:
			LOG('YampLyricsScreen: showCover: EXCEPT: ' + str(e), 'err')

	def updateInfoCyclic(self):
		if self.parent.coverChangedLyrics:  # also when stopped, the cover from the internet comes later
			self.parent.coverChangedLyrics = False
			self.showCover()
		if self.parent.playerState != STATE_PLAY:
			return
		self.showHideVideoPreview()
		length, self.songPos = self.parent.getSeekData()
		self.autoMove()
		if (self.songtitle, self.artist, self.album) != (self.parent.currTitle, self.parent.currArtist, self.parent.currAlbum):  # new Song
			LOG('YampLyricsScreen: updateInfoCyclic: new song: songtitle: %s  parentsongtitle: %s' % (self.songtitle, self.parent.currTitle), 'all')
			if self.parent.currentIsVideo and not config.plugins.yampmusicplayer.showLyricsOnVideo.value:
				self.close()
				return
			self.allowTimeEdit = False
			self.setTextBlueKey()
			if self.waitForSaveAnswer:
				return
			if self.timeStampChanged or self.lyrisFileChanged:
				self.waitForSaveAnswer = True
				self.setTextGreenKey()
				self.session.openWithCallback(self.saveConfirmed, MessageBox, _("Lyrics have been changed\nDo you want to save the lyrics file?"), default=True)
				return
			self.setSongInfo()
			self.setLcdText()
			self.getLyrics()
			self.autoMoveOn = True
			self.setTextYellowKey()
			self.setTextBlueKey()

	def saveConfirmed(self, answer):
		if answer:
			self.saveLyrics()
		self.timeStampChanged = self.lyrisFileChanged = False
		self.waitForSaveAnswer = False

	def buildNewLyrics(self):
		self.lyrics = lyricsClean(self.lyrics)
		self.tiStamp, self.tiStampMsec90, self.txtLines = textToList(self.lyrics)
		self.startIndex = 0
		self.showLines()
		self.lyricslist.moveToIndex(0)
		self.lyricsAutoSaveTimer.start((GETLYRICSTIMEOUT + 10) * 1000, True)

	def buildLyricsMenuList(self, text, timeStamp=None):
		self.lyricslist.setWithTimeStamp(timeStamp is not None)
		self.lyricslist.list = [(LyricslistEntryComponent(text=line, tiStamp=stamp),) for line, stamp in zip(text, timeStamp or [""] * len(text))]
		self.lyricslist.updateList()

# --------------- user key reactions -----------
	def keyGreen(self):
		if self.isDeletable():
			self.session.openWithCallback(self.deleteConfirmed, MessageBox, _("Do you want to delete the lyrics file\n%s ?") % (self.lyricsFileActive), default=False)
		elif isfile(self.lyricsFileNameLong):
			self.session.openWithCallback(self.overwriteConfirmed, MessageBox, _("Lyrics-file\n\n%s\n\nexisting already.\n\nDo you really want to overwrite ?") % (self.lyricsFileNameLong), default=False)
		else:
			self.saveLyrics()

	def isDeletable(self):  # unchanged lyrics from a file
		return self.pixNumLyrics in (LYRICSS_FILE, LYRICSS_LYRDIR) and not self.allowTimeEdit and not self.timeStampChanged and not self.lyrisFileChanged

	def keyYellow(self):
		self.autoMoveOn = not self.autoMoveOn
		self.setTextYellowKey()

	def keyBlue(self):
		index = self["lyrics"].getSelectionIndex()
		self.allowTimeEdit = not self.allowTimeEdit
		if self.allowTimeEdit:
			self.autoMoveOn = False
		self.showLines()
		self.lyricslist.moveToIndex(index)
		self.setTextBlueKey()
		self.setTextYellowKey()
		self.setTextGreenKey()

	def keyPause(self):
		self.parent.pause()

	def keyPlay(self):
		self.parent.play()
		self.showHideVideoPreview()

	def previousEntry(self):
		self.parent.previousEntry()

	def nextEntry(self):
		self.parent.nextEntry()

	def ok(self):
		self.setTimestamp()

	def keyStop(self):
		self.parent.stopEntry()
		self.showHideVideoPreview()

	def key1(self):
		self.parent.seekOwn(1)

	def key3(self):
		self.parent.seekOwn(3)

	def key4(self):
		self.parent.seekOwn(4)

	def key6(self):
		self.parent.seekOwn(6)

	def key7(self):
		self.parent.seekOwn(7)

	def key9(self):
		self.parent.seekOwn(9)

	def keyPercentJumpFwActions(self):
		if self.jumpFwLongActive:
			self.jumpFwLongActive = False
		else:
			self.parent.seekOwn(21)

	def keyPercentJumpBwActions(self):
		if self.jumpBwLongActive:
			self.jumpBwLongActive = False
		else:
			self.parent.seekOwn(22)

	def keyPercentJumpFwLActions(self):
		self.jumpFwLongActive = True
		self.parent.seekOwn(23)

	def keyPercentJumpBwLActions(self):
		self.jumpBwLongActive = True
		self.parent.seekOwn(24)

	def skipToListbegin(self):
		self.startIndex = 0
		self.showLines()
		self.lyricslist.moveToIndex(0)

	def skipToListend(self):
		self.startIndex = max(0, len(self.txtLines) - 1 - self.scrollLine) if self.lenLyricslist > self.scrollMinLines else 0
		self.showLines()
		self.lyricslist.moveToIndex(len(self.lyricslist) - 1)

	def keyExit(self):
		if self.timeStampChanged or self.lyrisFileChanged:
			self.session.openWithCallback(self.exitConfirmed, MessageBox, _("Lyrics  have been changed\nDo you want to save before exit?"), default=True)
		else:
			self.close()

	def exitConfirmed(self, answer):
		if answer:
			self.saveLyrics()
		self.close()

	def showHelp(self):
		if hasattr(HelpableScreen, 'showHelp'):
			HelpableScreen.showHelp(self)  # old method
		else:
			Screen.showHelp(self)  # new method

# --------------- lyrics edit functions
	def showMenu(self):  # Build Menu Entries
		menu = []
		try:
			if self.lyricsEditMode:
				menu.append(((_('deactivate edit mode (scroll over empty lines)')), 'editmode'))
			else:
				menu.append(((_('activate edit mode (empty lines also accessible)')), 'editmode'))
			menu.append(((_('edit selected line ')), 'editline'))
			menu.append(((_('add line after current ')), 'addline'))
			menu.append(((_('copy line ')), 'copyline'))
			menu.append(((_('insert copied line after current ')), 'insertline'))
			menu.append(((_('delete selected line')), 'delline'))
			if not any(self.tiStampMsec90):
				menu.append(((_('No time data in lyrics, no time offset option')), 'noOffset'))
			else:
				offsetVal = float(config.plugins.yampmusicplayer.karaokeFileOffsetVal.value) / 1000.0
				menu.append(((_('Set time stamp offset value for all times in file')), 'offsetval'))
				textPlus = _('Offset for timestamp (text later)     :   ')
				textMinus = _('Offset for timestamp  (text earlier) :  -')
				strOffset = '%.3f' % (offsetVal)
				menu.append(((textPlus + strOffset + ' s'), 'offsetpos'))
				menu.append(((textMinus + strOffset + ' s'), 'offsetneg'))
		except Exception as e:
			LOG('YampLyricsScreen: showMenu: EXCEPT: ' + str(e), 'err')
		if len(menu) >= 1:
			if self.parent.lyricsKarMsgboxShow:
				message = _("Lyrics Edit / Karaoke Timestamp Offset\n\nHint: You may try and test as much as you want, changes will be active 'on the fly' immediately, including offset in Karaoke Timestamp.\n\nYou will be asked before the file with any changes will be saved.\n\nThe different edit options also are described in the Help screen, Page 15. Reminder: Help Screen: INFO/EPG LONG\n\nDo you want to deactivate this message for the current session?")
				self.par1 = menu
				self.session.openWithCallback(self.karMsgboxShowCB, MessageBox, message, default=True, timeout=20)
			else:
				self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_('Lyrics Editor / Karaoke Timestamp Offset'), list=menu)

	def karMsgboxShowCB(self, answer):
		self.parent.lyricsKarMsgboxShow = not answer
		self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_('Lyrics Editor / Karaoke Timestamp Offset'), list=self.par1)

	def menuCallback(self, choice):
		if choice is None or choice[1] == "noOffset":
			return
		elif choice[1] == 'offsetval':
			try:
				self.session.openWithCallback(self.inputOffsetCb, InputBox, title=_('Please enter timestamp offset value in milliseconds'), text=' ' * 10, maxSize=10, type=Input.NUMBER)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: OffsetValO EXCEPT: ' + str(e), 'err')
			return
		elif choice[1] == 'offsetpos' or choice[1] == 'offsetneg':
			offsetVal = config.plugins.yampmusicplayer.karaokeFileOffsetVal.value
			if not offsetVal:
				return
			if choice[1] == 'offsetneg':
				offsetVal = offsetVal * (-1)
			try:
				addTimeOffset(offsetVal, self.tiStampMsec90, self.tiStamp)
				self.showLines()
				self.lyrisFileChanged = True
				self.setTextGreenKey()
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: addTimeOffset EXCEPT: ' + str(e), 'err')
			return
		try:
			self.editIndex = self["lyrics"].getSelectionIndex() + self.startIndex
		except Exception as e:
			LOG('YampLyricsScreen: menuCallback: editIndex EXCEPT: ' + str(e), 'err')
		textLine = self['lyrics'].getSelection().text.strip()
		if choice[1] == 'editmode':
			self.lyricsEditMode = not self.lyricsEditMode
			return
		elif choice[1] == 'editline':
			try:
				self.session.openWithCallback(self.editLineCb, InputBox, title=_('Edit lyrics line '), text=textLine, type=Input.TEXT)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: InputBox editline EXCEPT: ' + str(e), 'err')
		elif choice[1] == 'addline':
			try:
				self.session.openWithCallback(self.addLineCb, InputBox, title=_('Add lyrics line '), text='', type=Input.TEXT)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: InputBox editline EXCEPT: ' + str(e), 'err')
		elif choice[1] == 'copyline':
			self.copiedLine = textLine
		elif choice[1] == 'insertline':
			self.addLine(self.copiedLine)
		elif choice[1] == 'delline':
			for x in (self.tiStampMsec90, self.tiStamp, self.txtLines):
				x.pop(self.editIndex)
			if not self.txtLines:
				self.tiStampMsec90, self.tiStamp, self.txtLines = [0], [getTimeStamp(0)], [""]
			self.linesChanged(self.editIndex)

	def inputOffsetCb(self, result):
		if result and result.strip().isdigit():
			config.plugins.yampmusicplayer.karaokeFileOffsetVal.value = int(result)

	def editLineCb(self, result):
		if result is not None:
			self.txtLines[self.editIndex] = result.strip()
			self.linesChanged(self.editIndex)

	def addLineCb(self, result):
		if result is not None:
			self.addLine(result.strip())

	def addLine(self, text):
		index = self.editIndex + 1
		self.tiStampMsec90.insert(index, 0)
		self.tiStamp.insert(index, getTimeStamp(0))
		self.txtLines.insert(index, text)
		self.linesChanged(index)

	def linesChanged(self, index):
		self.lyrisFileChanged = True
		self.startIndex = min(self.startIndex, len(self.txtLines) - 1)
		self.showLines()
		self.lyricslist.moveToIndex(max(0, min(index, len(self.txtLines) - 1) - self.startIndex))
		self.setTextGreenKey()


# --------------- help functions

	def setTextGreenKey(self):
		if self.isDeletable():
			self["key_green"].setText(_("Delete"))
		else:
			self["key_green"].setText(_("Save"))

	def setTextYellowKey(self):
		if self.autoMoveOn:
			self["key_yellow"].setText(_("Auto move Off"))
		else:
			self["key_yellow"].setText(_("Auto move On"))

	def setTextBlueKey(self):
		if self.allowTimeEdit:
			self["key_blue"].setText(_("Disallow time edit"))
		else:
			self["key_blue"].setText(_("Allow time edit"))

	def triggerStartActions(self):
		self.setCover()
		self.setLcdText()

	def setLcdText(self):
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'off':
			return
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'running':
			self.updateLCDText(self.songtitle + ' - ' + self.artist + ' - ' + self.album, 1)
		else:
			self.updateLCDText(self.songtitle, 1)
			self.updateLCDText(self.artist, 2)
			self.updateLCDText(self.album, 3)

	def findPigElement(self):
		self.pigElement = None
		try:
			for element in self.renderer:
				if 'eVideoWidget' in str(vars(element)):
					self.pigElement = element
		except Exception as e:
			LOG('YampLyricsScreen: findPigElement: EXCEPT: ' + str(e), 'err')

	def showHideVideoPreview(self):
		if self.pigElement is not None:
			if self.videoPreviewOn is True:
				self.pigElement.instance.show()
			else:
				self.pigElement.instance.hide()

	def cleanup(self):
		self.isClosed = True  # answers from the internet can still arrive
		self.triggerTimer.stop()
		self.updateTimer.stop()
		self.lyricsAutoSaveTimer.stop()
		del self.triggerTimer
		del self.updateTimer
		del self.lyricsAutoSaveTimer

	def lockShow(self):
		pass

	def unlockShow(self):
		pass


class YampLyricsList(YampEntryList):
	def __init__(self):
		YampEntryList.__init__(self, False)
		self.withTimeStamp = False

	def buildEntry(self, item):
		self.w = self.l.getItemSize().width()
		self.h = self.myItemHeight
		res = [None]
		liney = int(self.fonth * 0.01) + 1
		lineh = int(self.fonth * 1.05)
		if self.withTimeStamp:
			widthTiStamp = int(lineh * 4.5)
			res.append(MultiContentEntryText(pos=(0, liney), size=(widthTiStamp, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=item.tiStamp if item.text.strip() else ""))
			res.append(MultiContentEntryText(pos=(widthTiStamp, liney), size=(self.w - widthTiStamp, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text="%s" % item.text))
		else:
			res.append(MultiContentEntryText(pos=(0, liney), size=(self.w, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text="%s" % item.text))
		return res

	def applySkin(self, desktop, parent):
		itemSkin = YampListSkin(parent.scale, {"itemFont": "Regular;27"}, {"itemFont": "Regular;18"})
		self.skinAttributes = itemSkin.takeAttributes(self.skinAttributes)
		self.itemFont = itemSkin.getFont("itemFont")
		self.fonth = int(fontRenderClass.getInstance().getLineHeight(self.itemFont))
		self.myItemHeight = int(self.fonth * 1.15)
		self.l.setItemHeight(self.myItemHeight)
		self.l.setFont(0, self.itemFont)
		return GUIComponent.applySkin(self, desktop, parent)

	def setWithTimeStamp(self, withTimeStamp):
		self.withTimeStamp = withTimeStamp


class LyricslistEntryComponent:
	def __init__(self, text="", tiStamp=""):
		self.text = text
		self.tiStamp = tiStamp
