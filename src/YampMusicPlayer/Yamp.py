#######################################################################
#
# YAMP - Yet Another Music Player
# Version 3.3.2 2024-03-22
# Coded by JohnHenry (c)2013 (up to V2.6.5)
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
# Thanks to the authors of Merlin Music Player and OpenPli Media
# Player for ideas and code snippets
#
#######################################################################

from base64 import b64decode
from datetime import datetime
from io import BytesIO
from itertools import zip_longest
from mutagen.flac import FLAC, Picture
from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from mutagen.oggvorbis import OggVorbis
from os import access, listdir, makedirs, remove, scandir, stat, W_OK, walk
from os.path import basename, dirname, exists, isdir, isfile, join, splitext
from PIL import Image
from random import shuffle
from re import compile, I, split, sub
from shutil import copyfile
from sqlite3 import connect, DatabaseError
from threading import Thread
from time import monotonic, strftime, time
from urllib.parse import quote, quote_plus
import xml.etree.ElementTree as xmlET

from enigma import ePythonMessagePump, eServiceReference, eTimer, iPlayableService, iServiceInformation

from Components.ActionMap import ActionMap, HelpableActionMap
from Components.config import config, configfile
from Components.Label import Label
from Components.Pixmap import MultiPixmap, Pixmap
from Components.ServiceEventTracker import InfoBarBase, ServiceEventTracker
from Components.Sources.Boolean import Boolean
from Screens.ChoiceBox import ChoiceBox
from Screens.HelpMenu import HelpableScreen
from Screens.InfoBarGenerics import InfoBarNotifications, InfoBarSeek
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard
from ServiceReference import ServiceReference
from Tools.BoundFunction import boundFunction
from Tools.Directories import resolveFilename, SCOPE_CONFIG

from . import _, __version__
from .myLogger import LOG
from .YampBoxDisplay import YampLcdText
from .YampCommonFunctions import cueSheets, getSongExtension, getSongFile, isLocalFile, isSameName, loadUrl, readID3Infos, readTextFile
from .YampConfig import YampConfigScreenV33
from .YampDatabaseList import DblistEntryComponent, DblistStackEntry, YampDatabaseList
from .YampFileFunctions import readRcButtonTexts, writeLcd, writeLcdRunning
from .YampFileList import YampFileList
from .YampGlobals import ALBUMLIST, ALBUMTITLELIST, APPLE_COUNTRIES, ARTISTALBUMLIST, ARTISTLIST, ARTISTTITLELIST, COVER_EXTENSIONS, COVER_MAXINDEX, COVER_SOURCES, COVERS_ALB, COVERS_APPLE, COVERS_DIRANY, COVERS_FLAC, COVERS_ONLINE, COVERS_M4A, COVERS_MP3, COVERS_MP4, COVERS_NO, COVERS_OGG, COVERS_TITLE, DATEALBUMLIST, DATELIST, DATETITLELIST, GENREALBUMLIST, GENRELIST, GENRETITLELIST, LYRICSS_NO, MEDIA_EXTENSIONS, MENULIST, PLAYLIST_EXTENSIONS, PLAYLISTLIST, SEARCHALBUMLIST, SEARCHALBUMTITLELIST, SEARCHARTISTLIST, SEARCHARTISTTITLELIST, SEARCHDATELIST, SEARCHFILELIST, SEARCHGENRELIST, SEARCHPLAYLISTLIST, SEARCHTITLELIST, STATE_NONE, STATE_PAUSE, STATE_PLAY, STATE_STOP, THREAD_FINISHED, THREAD_WORKING, TITLELIST, yampDir, yampTitlecaseNochange
from .YampHelp import YampHelpScreenV33
from .YampLyrics import YampLyricsScreenV33
from .YampLyricsFunctions import getLyricsID3, searchLyricsfromFiles, textToList
from .YampPixmaps import YampCoverArtPixmap, YampScreenSaver
from .YampPlayList import YampPlayList
from .YampPlaylistParsers import YampParserCue, YampParserE2pls, YampParserM3u, YampParserPls
from .YampSettings import dirExcludeOptions
from .YampSkin import getSkinFile, readSkin, YampClock
from .YampSongPosition import YampSongPosition
from .YampStreams import SERVERS, streams
from .YampVideoSpecial import YampVideoLyricsV33, YampVideoTitleV33

YAMPVERSION = f"V {__version__}"
VERSIONDATE = 20261229
DOWNLOADBASETIME = 125
FANARTDLTIMEMUL = 48
FANARTDLTIMEPERSONALMUL = 4
FANARTDLTIME = DOWNLOADBASETIME * FANARTDLTIMEMUL
FANARTDLTIMEPERSONAL = DOWNLOADBASETIME * FANARTDLTIMEPERSONALMUL
FANARTTVPERSAPIFILE = resolveFilename(SCOPE_CONFIG, "YampFanarttvPersonalApi.key")
INFOBARTEXTLIST = ('n/a', '   ', ' - ', ' . ')

AUDIO_EXTENSIONS = (".mp2", ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".wma")
COVER_MINSIZE = 500
COVER_STREAM = "/tmp/.id3coverart"
PLAYLISTSERVICES = " ".join(f"4098:{x[1:]}" for x in PLAYLIST_EXTENSIONS)
TITLESOFCATEGORY = {  # list with the titles of an entry
	ARTISTLIST: (ARTISTTITLELIST, "artistID"), SEARCHARTISTLIST: (ARTISTTITLELIST, "artistID"),
	ALBUMLIST: (ALBUMTITLELIST, "albumID"), ARTISTALBUMLIST: (ALBUMTITLELIST, "albumID"), GENREALBUMLIST: (ALBUMTITLELIST, "albumID"), DATEALBUMLIST: (ALBUMTITLELIST, "albumID"), SEARCHALBUMLIST: (ALBUMTITLELIST, "albumID"),
	GENRELIST: (GENRETITLELIST, "genreID"), SEARCHGENRELIST: (GENRETITLELIST, "genreID"),
	DATELIST: (DATETITLELIST, "dateID"), SEARCHDATELIST: (DATETITLELIST, "dateID"),
}
DB_ERROR, DB_EMPTY, DB_OK, DB_UPGRADED = range(4)
ALBUMCOVERNAMES = ("albumcover", "folder", "cover", "front")  # in this order


class YampScreenV33(YampLcdText, Screen, YampClock, InfoBarBase, InfoBarSeek, InfoBarNotifications, HelpableScreen):
	def __init__(self, session):
		global yampTitlecaseNochange
		self.setLogFiles()
		self.createPaths()
		try:  # create a coverlcd.png in /tmp
			copyfile(join(yampDir, "common/coverlcddummy.png"), "/tmp/coverlcd.png")
		except Exception as e:
			LOG('YampScreen: Init: create coverlcd.png: EXCEPT: %s' % (str(e)), 'err')
		Screen.__init__(self, session)
		self.memlog = config.plugins.yampmusicplayer.yampDebugMemory.value
		self.skin = readSkin("Yamp.xml")
		InfoBarBase.__init__(self)
		InfoBarNotifications.__init__(self)
		HelpableScreen.__init__(self)
		self.screenSaverFirstCall = True  # avoid switching to next picture on first call of timer
		self.screenSaverManOff = False
		self.isVideoFullScreen = False
		self.lyrics = ''
		self.lyricsKarMsgboxShow = True
		self.videoPreviewOn = False
		self.setTVOptions()
		self.session = session
		self.myOldService = self.session.nav.getCurrentlyPlayingServiceReference()
		if self.TvOff:
			self.session.nav.stopService()
		self.playlistparsers = {}  # parsers for external playlists
		self.addPlaylistParser(YampParserCue, ".cue")
		self.addPlaylistParser(YampParserM3u, ".m3u")
		self.addPlaylistParser(YampParserM3u, ".m3u8")
		self.addPlaylistParser(YampParserPls, ".pls")
		self.addPlaylistParser(YampParserE2pls, ".e2pls")
		self.playedSec = 0
		startingDir = config.plugins.yampmusicplayer.musicFilePath.value
		pattern = r"(?i)\.(%s)$" % "|".join(x[1:] for x in MEDIA_EXTENSIONS)
		self.filelist = YampFileList(startingDir, matchingPattern=pattern, useServiceRef=True, enableWrapAround=True, additionalExtensions=PLAYLISTSERVICES, showServers=True)
		self["filelist"] = self.filelist
		self.dblist = YampDatabaseList()
		self["dblist"] = self.dblist
		self["title"] = Label("YAMP Music Player  " + YAMPVERSION)
		self["actskin"] = Label(config.plugins.yampmusicplayer.yampSkin.getText())
		self["leftContentTitle"] = Label("")
		self["rightContentTitle"] = Label(_("P l a y l i s t"))
		self.playlist = YampPlayList()
		self["playlist"] = self.playlist
		self["songtitle"] = Label("")
		self["artist"] = Label("")
		self["album"] = Label("")
		self["year"] = Label("")
		self["genre"] = Label("")
		self["nextsong"] = Label(_("Next Song"))
		self["nextsongtitle"] = Label("")
		self["coverArt"] = YampCoverArtPixmap()
		self["screenSaver"] = YampScreenSaver()
		self["screenSaver"].hide()
		self["screenSaverBackground"] = Pixmap()
		self["screenSaverBackground"].hide()
		self["repeat"] = MultiPixmap()
		self["shuffle"] = MultiPixmap()
		self["saver"] = MultiPixmap()
		self["txtRepeat"] = Label()
		self["txtShuffle"] = Label()
		self["key_red"] = Label("")
		self["key_green"] = Label("")
		self["key_yellow"] = Label("")
		self["key_blue"] = Label("")
		self["textInfo"] = Label("INFO")
		self["textSaver"] = Label("PVR")
		self["fanartdownload"] = Label("")
		self["musicbrainzlogo"] = Boolean(False)
		self["fanartlogo"] = Boolean(False)
		self["downloadBackground"] = Label("")
		self["clockBackground"] = Pixmap()
		self["dateBackground"] = Pixmap()
		self["songInfoBg"] = Boolean(True)
		self["videoSize"] = Label("")  # next to the video preview
		self["session.CurrentService"] = Boolean(False)
		self["Song"] = YampSongPosition(self)
		self["karaoke"] = Boolean(False)
		self["karaokeBig"] = Boolean(False)
		self["bitRate"] = Label("")
		self["lyricsLine"] = Label("")
		self["lyricsLineBackground"] = Pixmap()
		self["lyricsLineBig"] = Label("")
		self["lyricsLineBackgroundBig"] = Pixmap()
		self["pathNameSSDia"] = Label("")
		self["pathNameSSDiaBackground"] = Pixmap()

# Timers
		self.screenSaverTimer = eTimer()
		self.screenSaverTimer.callback.append(self.screenSaverStartTimeout)
		self.coverScrollTimer = eTimer()
		self.coverScrollTimer.callback.append(self.coverScrollTimerTimeout)
		self.scrollTimer = eTimer()
		self.scrollTimer.callback.append(self.showScrolledEntry)
		self.artistChoiceTimer = eTimer()
		self.artistChoiceTimer.callback.append(self.closeArtistChoice)
		self.nextSlideTimer = eTimer()
		self.nextSlideTimer.callback.append(self.nextSlide)
		self.screenSaverManTimer = eTimer()
		self.screenSaverManTimer.callback.append(self.screenSaverMaxManOff)
		self.eofbugTimer = eTimer()
		self.eofbugTimer.callback.append(self.checkEOF)
		self.gapTimer = eTimer()
		self.gapTimer.callback.append(self.checkGap)
		self.startupTimer = eTimer()
		self.startupTimer.callback.append(self.startupChecks)
		self.blankVideoTimer = eTimer()
		self.blankVideoTimer.callback.append(self.stopBlankVideo)
		self.cueTimer = eTimer()  # end of a title of a cue sheet
		self.cueTimer.callback.append(self.cueEnd)
		self.cueSeekTimer = eTimer()
		self.cueSeekTimer.callback.append(self.checkCueSeek)
		self.cueTrack = None  # the running title if it is from a cue sheet
		self.cueSeekChecks = 0  # > 0: waiting for the jump to its start
		self.isCueEnd = False  # its end was reached, the file goes on
		self.isEndReached = False  # the end of the file
		self.hasStreamCover = False
		self.fanartDlTimer = eTimer()
		self.fanartDlTimer.callback.append(self.fanartDlOk)
		self.fanartDisplayTimer = eTimer()
		self.fanartDisplayTimer.callback.append(self.fanartDisplayStop)
		self.karaokeTimer = eTimer()
		self.karaokeTimer.callback.append(self.checkKaraoke)
		self.karaokeTime = 250  # update time Karaoke line (ms)
		self.karaokeMaxtimeTimer = eTimer()
		self.karaokeMaxtimeTimer.callback.append(self.karaokeMaxtimeTimeout)
		self.dbUpgradeInfo331 = 0
		self.dbUpgradeInfo332 = 0

		# Action maps
		self["Actions"] = HelpableActionMap(self, "YampActions",
		{
			"ok": (self.ok, _("Open dir, append to playlist | Play title, toggle screensaver")),
			"play": (self.play, _("Insert into playlist and play")),
			"playLong": (self.playLong, _("Insert incl. subdirs into playlist and play")),
			"pause": (self.pause, _("Pause/resume title")),
			"stop": (self.stopEntry, _("Stop title")),
			"exit": (self.exit, _("Exit screensaver, subscreens or YAMP")),
			"menu": (self.showMenu, _("Show context menu")),
			"prevTitle": (self.previousKey, _("Play previous title")),
			"nextTitle": (self.nextEntry, _("Play next title")),
			"prevBouquet": (self.pageup, _("Previous page")),
			"nextBouquet": (self.pagedown, _("Next page")),
			"right": (self.switchToPlayList, _("Switch to playlist, Screensaver: next slide")),
			"left": (self.switchToFileList, _("Switch to filelist/database, Screensaver: previous slide")),
			"info": (self.showLyrics, _("Show lyrics")),
			"infoLong": (self.infoLongActions, _("Show Yamp Help Screen")),
			"toggleSaver": (self.pausePlaySlideShow, _("Pause/resume screensaver slideshow")),
			"altMoveTop": (self.skipToListbegin, _("Move to start of list")),
			"altMoveEnd": (self.skipToListend, _("Move to end of list")),
			"Tv": (self.tvActions, _("Toggle repeat")),
			"Radio": (self.radioActions, _("Toggle shuffle")),
			"Audio": (self.toggleSsBg, _("Display/Hide Infobar")),
			"Pvr": (self.pvrActions, _("Activate/deactivate screensaver slideshow")),
			"Text": (self.keyTextActions, _("Show/hide Lyrics Line ")),
			"TextLong": (self.keyTextLongActions, _("Show/hide Big Lyrics Line (Karaoke)")),
			"key5": (self.key5Actions, _("Jump back to current playing song")),
			"redLong": (self.redLongActions, _("Screensaver: Blacklist current picture (don't show again)")),
			"keyPercentJumpFw": (self.keyPercentJumpFwActions, _("Jump Forward 10%")),
			"keyPercentJumpBw": (self.keyPercentJumpBwActions, _("Jump Backward 10%")),
			"keyPercentJumpFwLong": (self.keyPercentJumpFwLActions, _("Jump Forward 20%")),
			"keyPercentJumpBwLong": (self.keyPercentJumpBwLActions, _("Jump Backward 20%")),
		}, -2)
		self["OtherActions"] = ActionMap(["YampOtherActions"],
		{
			"up": self.moveup,
			"down": self.movedown,
			"moveTop": self.skipToListbegin,
			"moveEnd": self.skipToListend,
			"red": self.redActions,
			"green": self.greenActions,
			"greenLong": self.greenLongActions,
			"yellow": self.yellowActions,
			"yellowLong": self.yellowLongActions,
			"blue": self.blueActions,
			"blueLong": self.blueLongActions,
			"TvLong": self.tvLongActions,
			"RadioLong": self.radioLongActions,
		}, -2)

		self["HelpActions"] = ActionMap(["YampHelpActions"],
		{
			"help": self.showHelp,
		}, -2)
		InfoBarSeek.__init__(self, actionmap="YampSeekActions")
		self.manKeyScreensaver = config.plugins.yampmusicplayer.manKeyScreensaver.value
		self.currList = "dblist" if config.plugins.yampmusicplayer.startWithDatabase.value else "filelist"
		self.currPath = ""
		self.currFilePath = startingDir
		self.extPlaylistName = ""  # no external playlist loaded
		self.repeat = config.plugins.yampmusicplayer.repeatPlaylistAtEnd.value
		self.ssBackground = config.plugins.yampmusicplayer.screenSaverBg.value
		self.playLongActive = False
		self.redLongActive = False
		self.greenLongActive = False
		self.yellowLongActive = False
		self.blueLongActive = False
		self.infoLongActive = False
		self.textLongActive = False
		self.tvLongActive = False
		self.radioLongActive = False
		self.jumpFwLongActive = False
		self.jumpBwLongActive = False
		self.previousPressed = False
		self.dbStack = []  # for navigation in the database list
		self.dbCache = {}  # entries of the long lists
		self.databaseChanged = True
		self.currTitle = ""
		self.currArtist = ""
		self.currAlbum = ""
		self.currLength = ""
		self.currTracknr = -1
		self.currGenre = ""
		self.currYear = ""
		self.currDate = ""
		self.currBitRate = ""
		self.nextsongtitle = ""
		self.nextSongDisplay = ""
		self.previousIsVideo = False
		self.blankVideoInserted = -1
		self.slidePath = ""
		self.ownSlides = []
		self.ownSlidesSource = None
		self.songLengths = {}  # seconds of the titles seen so far
		self.playlistLengths = []  # seconds of the titles in the playlist
		self.totalRemaining = 0
		self.infoPath = ""  # the title or directory whose information is shown
		self.stoppedChecks = 0  # checkEOF: playback position without change
		self.positionMoves = False  # some images always report the same position for audio files
		self.useClock = False  # then the own clock is used
		self.streamStarts = (0,)  # GStreamer can count from 0 again after a jump or a pause in a stream
		self.clockPosition = 0  # own playing time in 1/90000 seconds up to clockStart
		self.clockStart = 0  # monotonic() of the last start, 0 = stopped
		self.playlistLoaded = False
		self.screenSaverActive = False
		self.slideShowPaused = False
		self.playerState = STATE_NONE
		self.currentIsVideo = False
		self.configScreenActive = False
		self.lyricsScreenActive = False
		self.dbScreenActive = False
		self.virtKeyboardActive = False
		self.pixNumCover = COVERS_NO
		self.requestNum = 0
		self.coverIndex = 0
		self.coverChangedLyrics = False  # for Lyrics
		self.artistIdFanart = 0  # for fanart download
		self.artistFanartDl = ''  # for fanart download
		self.artistFanartDlFinished = False
		self.fanartDlTime = FANARTDLTIME
		self.fanartNumberDl = 0  # total number of available new pictures
		self.fanartSuccessDl = 0  # total number of succesfully downloadedpictures
		self.infoBarNaReplace = 'n/a'
		self.fanarttvAppApikey = '560a6463c90eaa2c586b6abe1c936826'
		self.fanarttvPersonalApikey = ''
		self.videoStartMode = config.plugins.yampmusicplayer.videoAutoFull.value
		self.lyricsPlayOffsetTime90 = config.plugins.yampmusicplayer.lyricsPlayOffsetTime.value * 90
		self.lastPlaylistSearch = ''
		self.lastTextSearch = ''
		self.lastDbSearch = ''
		self.pigElement = self.elementClock = self.elementDate = None
		self.previousCalcLenLists = False
		self.previousFanartDLconfig = ''
		self.artistBgPicsList = []
		self.newArtistBg = False
		self.onLayoutFinish.append(self.layoutFinished)
		self.onClose.append(self.cleanup)
		self.oldLyricsText = ''  # last found Lyrics text
		self.displayLyricsText = ''  # lyrics text in display
		self.oldTiStampMsec90 = -1
		self.lyricsLineShow = False
		self.lyricsLineShowBig = False
		self["lyricsLine"].hide()
		self["lyricsLineBig"].hide()
		self["actPlayNumber"] = Label("0 / 0")
		self["txtPlayLen"] = Label(_("total:"))
		self["playLen"] = Label("00:00:00")
		self["txtPlayLenRem"] = Label(_("remaining:"))
		self["playLenRem"] = Label("00:00:00")
		self.__event_tracker = ServiceEventTracker(screen=self, eventmap={
				iPlayableService.evUpdatedInfo: self.__evUpdatedInfo,
				iPlayableService.evUpdateTags: self.__evUpdateTags,
				iPlayableService.evVideoSizeChanged: self.updateVideoSize,
				iPlayableService.evUser + 10: self.__evAudioDecodeError,
				iPlayableService.evUser + 11: self.__evVideoDecodeError,
				iPlayableService.evUser + 12: self.__evPluginError,
				getattr(iPlayableService, "evUpdateIDv3Cover", iPlayableService.evUser + 13): self.streamCoverLoaded,
			})
		try:
			with open(join(yampDir, "NoTitlecase.txt"), encoding="utf-8") as f:
				yampTitlecaseNochange = [x for x in f.read().splitlines() if x and not x.startswith(("#", "\t"))]
		except (OSError, ValueError) as e:
			LOG(f"YampScreenV33: __init__: {e}", "err")

	def setLogFiles(self):
		self.logpath = config.plugins.yampmusicplayer.debugPath.value
		self.timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
		config.plugins.yampmusicplayer.debugFile.value = join(self.logpath, f"yamp_debug_{self.timestamp}.log")
		self.memlogfile = join(self.logpath, f"yamp_mem_{self.timestamp}.log")

	def createPaths(self):
		settings = config.plugins.yampmusicplayer
		for path in (settings.debugPath, settings.databasePath, settings.lyricsPath, settings.playlistPath, settings.screenSaverArtworkPath):
			try:
				makedirs(path.value, exist_ok=True)
			except OSError as err:
				LOG(f"YampScreen: createPaths: {err}", "err")

	def setTVOptions(self):
		showTvConfig = config.plugins.yampmusicplayer.yampShowTV.value
		self.TvOff = showTvConfig == 'no'
		self.TvStart = showTvConfig == 'AudioPicStart'
		self.TvAudio = showTvConfig == 'Audio'
		self.Tv = showTvConfig == 'AudioPic'

	def key5Actions(self):
		if self.playlist.getPlayingIndex() >= 0:
			self.playlist.moveToIndex(self.playlist.getPlayingIndex())
			self.updatePlaylistInfo()

	def isOldCustomSkin(self):  # own skin without the file for the actual version
		skin = config.plugins.yampmusicplayer.yampSkin.value
		return "custom" in skin.lower() and not isfile(join(yampDir, "skins", skin, f"V{__version__}.ver"))

	def lockShow(self):
		pass

	def unlockShow(self):
		pass

	def findPigElement(self):
		self.pigElement = None
		try:
			for element in self.renderer:
				if "eVideoWidget" in str(vars(element)):
					self.pigElement = element
		except Exception as e:
			LOG('YampScreen: findPigElement: EXCEPT: %s' % (str(e)), 'err')

	def showHideVideoPreview(self, show):
		if self.pigElement is not None:
			self.videoPreviewOn = show
			if show:
				self.pigElement.show()
			else:
				self.pigElement.hide()
		self.updateVideoSize()

	def updateVideoSize(self):
		service = self.session.nav.getCurrentService() if self.videoPreviewOn else None
		info = service and service.info()
		width = info.getInfo(iServiceInformation.sVideoWidth) if info else 0
		height = info.getInfo(iServiceInformation.sVideoHeight) if info else 0
		self["videoSize"].setText(f"{width}\nx\n{height}" if width > 0 and height > 0 else "")

# Start and end methods, handle some events from e2
	def layoutFinished(self):
		try:
			self.findPigElement()
			self.showHideVideoPreview(False)  # layout finished
		except Exception as e:
			LOG('YampScreen: layoutFinished: showHideVideoPreview: EXCEPT: %s' % (str(e)), 'err')
		self.dbUpgradeInfo331, self.dbUpgradeInfo332 = prepareDatabase()
		self["fanartdownload"].hide()
		self["downloadBackground"].hide()
		self.currDblist = DblistStackEntry()
		self.buildDbMenuList(MENULIST, menutitle=_("M u s i c  D a t a b a s e"))
		if config.plugins.yampmusicplayer.startWithDatabase.value:
			self.setLeftContent("dblist")
		else:
			self.setLeftContent("filelist")
		self.setRepeatButton()
		self.setShuffleButton()
		self.setHelpTexts()
		self.setColorButtons()
		self["songInfoBg"].setBoolean(False)
		self["lyricsLineBackground"].hide()
		self["lyricsLineBackgroundBig"].hide()
		if config.plugins.yampmusicplayer.displaySkinname.value:
			self["actskin"].show()
		else:
			self["actskin"].hide()
		if config.plugins.yampmusicplayer.showPlayListLen.value:
			self["playLen"].show()
			self["txtPlayLen"].show()
			self["playLenRem"].show()
			self["txtPlayLenRem"].show()
		else:
			self["playLen"].hide()
			self["txtPlayLen"].hide()
			self["playLenRem"].hide()
			self["txtPlayLenRem"].hide()
		try:
			self.updatePlaylistInfo()
		except Exception as e:
			LOG('YampScreen: layoutFinished: updatePlaylistInfo: EXCEPT: %s' % (str(e)), 'err')
		try:
			self.createLcdCoverImage(getSkinFile("no_coverArt.png"))
		except Exception as e:
			LOG('YampScreen: layoutFinished: createLcdCoverImage: EXCEPT: %s' % (str(e)), 'err')
		self.startupTimer.start(1000, True)
		try:
			self.infoBarNaReplace = INFOBARTEXTLIST[int(config.plugins.yampmusicplayer.displayUnknown.value)]
		except Exception as e:
			LOG('YampScreen: layoutFinished: infoBarNaReplace: EXCEPT: %s' % (str(e)), 'err')
		self.searchFanartConfig = config.plugins.yampmusicplayer.searchFanart.value
		if isfile(FANARTTVPERSAPIFILE):
			with open(FANARTTVPERSAPIFILE, encoding="utf-8-sig", errors="replace") as f:
				keyname = f.read().strip()
			LOG('YampScreen: layoutFinished: read personal API key from file: len: %d' % (len(keyname)), 'all')
			if len(keyname) > 30:
				self.fanarttvPersonalApikey = keyname
				config.plugins.yampmusicplayer.fanarttvPersonal.value = self.fanarttvPersonalApikey
		self.fanarttvPersonalApikey = config.plugins.yampmusicplayer.fanarttvPersonal.value
		if self.fanarttvPersonalApikey.strip().startswith('1234567890abcdef'):
			self.fanarttvPersonalApikey = ''
		if 'abcdef7890' in self.fanarttvPersonalApikey.strip():
			self.fanarttvPersonalApikey = ''
		try:
			self.findClockElement()
		except Exception as e:
			LOG('YampScreen: layoutfinished: call findClockElement: EXCEPT: %s' % (str(e)), 'err')
		try:
			self.showHideClock()
		except Exception as e:
			LOG('YampScreen: layoutfinished: call showHideClock: EXCEPT: %s' % (str(e)), 'err')
		txtInfo, txtSaver, dummy = readRcButtonTexts()
		self["textInfo"].setText(txtInfo)
		self["textSaver"].setText(txtSaver)
		if config.plugins.yampmusicplayer.searchFanart.value == 'always':
			config.plugins.yampmusicplayer.searchFanart.value = '60'
			config.plugins.yampmusicplayer.searchFanart.save()
		self.searchFanartConfig = config.plugins.yampmusicplayer.searchFanart.value
		self.showHideSlideName(False)
		self.checkCoverScroll()

	def showHideClock(self, mode="Standard"):
		if mode != "Standard" or not self.screenSaverActive:
			YampClock.showHideClock(self, mode)

	def movePlaylistEntry(self, number):  # < 0: up
		self.resetScreenSaverTimer()
		wrap = config.plugins.yampmusicplayer.wrapMovePlaylist.value
		if number < 0:
			self.playlist.moveEntryUpMul(self.playlist.getSelectionIndex(), -number, wrap)
		else:
			self.playlist.moveEntryDownMul(self.playlist.getSelectionIndex(), number, wrap)
		self.playlistChanged()

	def playlistChanged(self):
		self.playlist.updateList()
		self.recalcLenListsComplete()
		self.updatePlaylistInfo()
		self.updateNextSong()

	def redActions(self):
		if self.redLongActive:
			self.redLongActive = False
		elif not self.screenSaverActive and not self.isVideoFullScreen:
			if self.currList == "playlist":
				self.movePlaylistEntry(-1)
			else:
				if self.currList == "filelist":
					self.currList = "dblist"
					if self.databaseChanged:
						self.updateDbMenuList()
						self.databaseChanged = False
				else:  # dblist
					self.currList = "filelist"
				self.setLeftContent(self.currList)
				self.setColorButtons()
				self.updateLCDInfo()

	def greenActions(self):
		if self.greenLongActive:
			self.greenLongActive = False
		elif not self.screenSaverActive and not self.isVideoFullScreen:
			if self.currList == "playlist":
				self.movePlaylistEntry(1)
			else:
				if self.currList == "filelist":
					if self.filelist.canDescent():
						self.addDir(self.filelist.getFilename(), recursive=False)
					else:
						self.addFile()
				else:
					self.addDatabaseEntry()
				self.playlist.moveToIndex(len(self.playlist) - 1)
				self.movedown()
				self.playlistChanged()

	def yellowActions(self):
		if self.yellowLongActive:
			self.yellowLongActive = False
		else:
			if not self.screenSaverActive and not self.isVideoFullScreen:
				self.resetScreenSaverTimer()
				if self.currList == "filelist":
					if self.isFromServer():
						return
					if self.filelist.canDescent():
						self.showDatabaseScreen()
					else:
						self.addFileToDb()
					self.movedown()
					self.databaseChanged = True
				elif self.currList == "dblist":
					numChoice = self.dblist.getSelectionIndex()
					choice = self.dblist.getSelection()
					if choice is None or choice.nav:
						return
					if self.dblist.mode in (ARTISTLIST, SEARCHARTISTLIST):
						self.pushDblistStack(numChoice)
						self.buildDbMenuList(mode=ARTISTALBUMLIST, query=choice.artistID, menutitle=choice.artist)
					elif self.dblist.mode in (GENRELIST, SEARCHGENRELIST):
						self.pushDblistStack(numChoice)
						self.buildDbMenuList(mode=GENREALBUMLIST, query=choice.genreID, menutitle=choice.genre)
					elif self.dblist.mode in (TITLELIST, ARTISTTITLELIST, GENRETITLELIST, DATETITLELIST, SEARCHTITLELIST, SEARCHFILELIST, SEARCHARTISTTITLELIST):
						self.pushDblistStack(numChoice)
						self.buildDbMenuList(mode=ALBUMTITLELIST, query=choice.albumID, menutitle=choice.album)
					elif self.dblist.mode in (ALBUMTITLELIST, SEARCHALBUMTITLELIST):
						self.pushDblistStack(numChoice)
						self.buildDbMenuList(mode=ARTISTTITLELIST, query=choice.artistID, menutitle=choice.artist)
					self.setLeftContentTitle()
					self.setColorButtons()
				else:
					self.saveCover(splitext(self.infoPath)[0], _("Cover saved"), _("Saving cover failed"))

	def isFromServer(self):  # the addresses of a media server can change
		isRemote = streams.isRemote(self.filelist.getFilename())
		if isRemote:
			self.session.open(MessageBox, _("Titles of media servers cannot be added to the database"), type=MessageBox.TYPE_INFO, timeout=5)
		return isRemote

	def saveCover(self, destination, msgSaved, msgFailed):
		src = self["coverArt"].getFileName()
		if src and isfile(src) and isfile(getSongFile(self.infoPath)) and self.pixNumCover % COVERS_NO:  # not the picture for "no cover"
			try:
				copyfile(src, destination + splitext(src)[1])
				self.session.open(MessageBox, msgSaved, type=MessageBox.TYPE_INFO, timeout=2)
			except OSError as e:
				LOG(f"YampScreen: saveCover: {e}", "err")
				self.session.open(MessageBox, msgFailed, type=MessageBox.TYPE_INFO, timeout=30)

	def blueActions(self):
		if self.blueLongActive:
			self.blueLongActive = False
		else:
			if not self.screenSaverActive and not self.isVideoFullScreen and self.currList == "playlist":
				self.deleteEntry()
				self.updatePlaylistInfo()
			self.resetScreenSaverTimer()

	def redLongActions(self):
		self.redLongActive = True
		if self.isVideoFullScreen:
			return
		if self.screenSaverActive:
			self.askBlackList()
		elif self.currList == "playlist":
			self.movePlaylistEntry(-config.plugins.yampmusicplayer.playlistMoveMulti.value)

	def askBlackList(self):
		if len(self["screenSaver"]) < 2:
			self.session.open(MessageBox, _("Slide is the last slide and can not be removed"), type=MessageBox.TYPE_INFO, timeout=5)
			return
		currSlide = self["screenSaver"].getCurrentSlide()
		if currSlide and currSlide != join(yampDir, "saverblank/black.png"):
			settings = config.plugins.yampmusicplayer
			if settings.screenSaverMode.value in ("artwork", "artworkCustom") and currSlide.startswith(settings.screenSaverArtworkPath.value):
				slidepath = settings.screenSaverArtworkPath.value
			elif settings.screenSaverMode.value == "artworkCustom":
				slidepath = settings.screenSaverSlidePath.value
			else:
				slidepath = self.slidePath
			message = _('this picture will be blacklisted to %sblacklist.txt\nand will not be shown any more!\n\ndo you really want to blacklist this picture?') % (slidepath)
			self.session.openWithCallback(boundFunction(self.blackListConfirmed, slidepath, currSlide), MessageBox, message)

	def greenLongActions(self):
		self.greenLongActive = True
		if self.screenSaverActive or self.isVideoFullScreen:
			return
		if self.currList == "playlist":
			self.movePlaylistEntry(config.plugins.yampmusicplayer.playlistMoveMulti.value)
			return
		if self.currList == "filelist":
			if self.filelist.canDescent():
				self.addDir(self.filelist.getFilename(), recursive=True)
			else:
				self.addAllFiles()
		elif self.dblist.mode >= TITLELIST:
			for x in self.dblist.getDatabaseList():
				if not x[0].nav:
					self.addService(ServiceReference(x[0].ref).ref, x[0].title, x[0].artist)
		self.playlist.moveToIndex(len(self.playlist) - 1)
		self.playlistChanged()

	def yellowLongActions(self):
		self.yellowLongActive = True
		if not self.screenSaverActive and not self.isVideoFullScreen:
			if self.currList == "filelist":
				if self.isFromServer():
					return
				if self.filelist.canDescent():
					self.showDatabaseScreen(recursive=True)
				else:
					self.addFileToDb()
				self.movedown()
				self.databaseChanged = True
			elif self.currList == "dblist":
				if self.dblist.mode in (TITLELIST, ALBUMTITLELIST, GENRETITLELIST, SEARCHTITLELIST, SEARCHFILELIST, SEARCHALBUMTITLELIST):
					choice = self.dblist.getSelection()
					if choice is None or choice.nav:
						return
					self.pushDblistStack(self.dblist.getSelectionIndex())
					self.buildDbMenuList(mode=ARTISTTITLELIST, query=choice.artistID, menutitle=choice.artist)
				self.setLeftContentTitle()
				self.setColorButtons()
			else:
				self.saveCover(join(dirname(self.infoPath), "albumcover"), _("Albumcover saved"), _("Saving albumcover failed"))

	def blueLongActions(self):
		self.blueLongActive = True
		self.resetScreenSaverTimer()
		if not self.screenSaverActive and not self.isVideoFullScreen and self.currList == "playlist":
			self.hideScreenSaver()
			self.session.openWithCallback(self.clearPlaylistConfirmed, MessageBox, _("Do you really want to delete the current playlist?"), default=False, timeout=10)

	def infoLongActions(self):
		self.infoLongActive = True
		try:
			self.session.openWithCallback(self.helpScreenCB, YampHelpScreenV33)
		except Exception as e:
			LOG('YampScreen: infoLongActions: openHelpScreen: EXCEPT: %s' % (str(e)), 'err')

	def keyPercentJumpFwActions(self):
		if self.jumpFwLongActive:
			self.jumpFwLongActive = False
		else:
			self.seekOwn(21)

	def keyPercentJumpBwActions(self):
		if self.jumpBwLongActive:
			self.jumpBwLongActive = False
		else:
			self.seekOwn(22)

	def keyPercentJumpFwLActions(self):
		self.jumpFwLongActive = True
		self.seekOwn(23)

	def keyPercentJumpBwLActions(self):
		self.jumpBwLongActive = True
		self.seekOwn(24)

	def helpScreenCB(self):
		config.plugins.yampmusicplayer.lastVersionDate.value = VERSIONDATE
		config.plugins.yampmusicplayer.lastVersionDate.save()

	def setScreensaverBg(self):
		try:
			if self.ssBackground:
				self["screenSaverBackground"].setZPosition(4)  # 4  5
				self["screenSaver"].setZPosition(5)  # 5  9
			else:
				self["screenSaverBackground"].setZPosition(9)  # 9  1
				self["screenSaver"].setZPosition(10)  # 10 10
		except Exception as e:
			LOG('YampScreen: setScreensaverBg: setZPosition : EXCEPT : %s' % (str(e)), 'err')
		try:
			self["screenSaver"].refreshPic()
		except Exception as e:
			LOG('YampScreen: setScreensaverBg: refreshPic : EXCEPT : %s' % (str(e)), 'err')

	def memoryLog(self):
		try:
			with open("/proc/meminfo", "r") as f:
				memlines = f.read().splitlines()
			conffilepath = join(self.logpath, "yamp_memlog.cfg")  # the numbers of the wanted lines
			if isfile(conffilepath):
				with open(conffilepath, "r") as f:
					numbers = [int(x) for x in f.read().split(",")]
			else:
				numbers = range(len(memlines))
				with open(conffilepath, "w") as f:
					f.write(",".join(str(x) for x in numbers))
			with open(self.memlogfile, "a") as f:
				f.write(datetime.now().strftime("%Y.%m.%d-%H:%M:%S.%f") + "\n")
				f.write("".join(f"{x}:\t{memlines[x]}\n" for x in numbers if x < len(memlines)) + "\n")
		except (OSError, ValueError) as e:
			LOG(f"YampScreen: memoryLog: {e}", "err")

	def exit(self):
		self.exitYamp = True
		if self.screenSaverActive and not self.isVideoFullScreen:
			self.resetScreenSaverTimer()
			return
		if config.plugins.yampmusicplayer.newExitKey.value:
			# new exit key: no immediate exit of yamp in dblist / filelist
			if self.currList == 'dblist' and self.dblist.mode > MENULIST:
				self.exitYamp = False
			if self.currList == 'filelist':
				if self.filelist.isServerFolder():
					self.exitYamp = False
				elif self.filelist.canDescent():
					try:
						strConfigPath = config.plugins.yampmusicplayer.musicFilePath.value
						strPath = self.filelist.getSelection()[0] or ""
						if self.filelist.getSelectionIndex() == 0 and strPath == strConfigPath:
							self.exitYamp = False
						else:
							Pos = strPath.rfind('/', 0, len(strPath) - 1)
							strPath = strPath[:Pos + 1]
							if len(strPath) > len(strConfigPath):
								self.exitYamp = False
					except Exception as e:
						LOG('YampScreen: exit(): filelist is directory: EXCEPT : %s' % (str(e)), 'err')
				else:
					self.exitYamp = False

			if not self.exitYamp:
				try:
					self.skipToListbegin()
				except Exception as e:
					LOG('YampScreen: exit(): skipToListbegin: EXCEPT: %s' % (str(e)), 'err')
				try:
					self.ok()
				except Exception as e:
					LOG('YampScreen: exit(): ok: EXCEPT: %s' % (str(e)), 'err')
				self.setLeftContentTitle()
				return
		self.hideScreenSaver()
		if config.plugins.yampmusicplayer.searchFanart.value == 'always':
			config.plugins.yampmusicplayer.searchFanart.value = self.previousFanartDLconfig
		config.plugins.yampmusicplayer.searchFanart.save()
		if config.plugins.yampmusicplayer.yampConfirmExit.value:
			self.session.openWithCallback(self.exitConfirmed, MessageBox, _("Do you really want to exit?"))
		else:
			self.exitConfirmed(True)

	def exitConfirmed(self, answer):
		if not answer:  # no exit
			self.resetScreenSaverTimer()
		else:
			if self.playlistLoaded:  # immediate exit before Yamp was fully loaded: keep the saved playlist
				self.saveLastPlaylist()
			if config.plugins.yampmusicplayer.saveLastFilebrowserPath.value and not self.filelist.isServerFolder():
				try:
					config.plugins.yampmusicplayer.musicFilePath.value = self["filelist"].getCurrentDirectory()
				except Exception:
					config.plugins.yampmusicplayer.musicFilePath.value = ""
				if config.plugins.yampmusicplayer.musicFilePath.value:
					config.plugins.yampmusicplayer.musicFilePath.save()
			config.plugins.yampmusicplayer.shuffle.value = self.playlist.isShuffeled
			config.plugins.yampmusicplayer.shuffle.save()
			config.plugins.yampmusicplayer.repeatPlaylistAtEnd.value = self.repeat
			config.plugins.yampmusicplayer.repeatPlaylistAtEnd.save()
			if self.leftContent == "dblist":
				config.plugins.yampmusicplayer.startWithDatabase.value = True
			else:
				config.plugins.yampmusicplayer.startWithDatabase.value = False
			config.plugins.yampmusicplayer.startWithDatabase.save()
			self.currentIsVideo = False
			configfile.save()
			self.close(self.session, self.myOldService)

	def saveLastPlaylist(self):
		settings = config.plugins.yampmusicplayer
		save = settings.savePlaylistOnExit.value
		for filename, entries in (("yampsl.e2pls", self.playlist.shadowList), ("yamp.e2pls", self.playlist.list)):
			parser = YampParserE2pls()
			for x in entries if save else ():
				parser.addService(ServiceReference(x[0]))
			parser.save(resolveFilename(SCOPE_CONFIG, filename))
		if save:
			index = self.playlist.getPlayingIndex()
			settings.lastPlaylistIndex.value = index if index >= 0 else self.playlist.getSelectionIndex()
			settings.lastPlaylistIndex.save()

	def cleanup(self):
		self.isClosed = True  # answers from the internet can still arrive
		self.filelist.closeServers()
		for name in ("screenSaverTimer", "coverScrollTimer", "scrollTimer", "artistChoiceTimer", "nextSlideTimer", "screenSaverManTimer", "eofbugTimer", "gapTimer", "startupTimer", "blankVideoTimer", "cueTimer", "cueSeekTimer", "fanartDlTimer", "fanartDisplayTimer", "karaokeTimer", "karaokeMaxtimeTimer"):
			getattr(self, name).stop()
			delattr(self, name)
		for file in listdir('/tmp/'):
			if file.startswith('.coverart') or file == '.cover' or join("/tmp", file) == COVER_STREAM:
				remove(join('/tmp/', file))

	def makeNextSongDisplay(self):
		title, artist, album = self.nextsongtitle, self.nextsongartist, self.nextsongalbum
		layouts = ((title, artist, album), (title, album, artist), (artist, title, album), (artist, album, title), (title, artist), (title, album), (artist, title), (artist, album), (title,))
		self.nextSongDisplay = "  -  ".join(layouts[int(config.plugins.yampmusicplayer.displayNext.value)]) if title else ""

	def updateNextSong(self):
		if self.memlog:
			self.memoryLog()
		self.nextsongtitle = self.nextsongalbum = self.nextsongartist = ""
		index = self.playlist.getPlayingIndex() + 1
		if index >= len(self.playlist) and self.repeat:
			index = 0
		if index < len(self.playlist):
			path = self.playlist.getServiceRefList()[index].getPath()
			self.nextsongtitle, self.nextsongalbum, genre, self.nextsongartist, albumartist, date, length, tracknr, strBitrate = readID3Infos(path)
		self.makeNextSongDisplay()
		self.updateSingleMusicInformation("nextsongtitle", self.nextSongDisplay)

	def CheckIfNormalSongStarted(self):
		actservice = self.session.nav.getCurrentlyPlayingServiceReference()
		return actservice is not None and actservice != self.myOldService

	def getPlayingPath(self):
		index = self.playlist.getPlayingIndex()
		return self.playlist.getServiceRefList()[index].getPath() if 0 <= index < len(self.playlist) else ""

	def __evUpdatedInfo(self):
		if not self.CheckIfNormalSongStarted():
			return
		actPath = self.getPlayingPath()
		if not actPath:
			return
		hasNewTags = streams.isRemote(actPath) and self.readStreamTags(actPath)
		if self.currPath == actPath:
			if hasNewTags:  # next song of a radio station
				self.updateMusicInformation(actPath, isChanged=True)
				self.buildNewLyricsKaraoke()
		else:
			# for 'next song'
			self.updateNextSong()
			self.fanartDisplayStop()
			# for 'actual title'
			# __evUpdatedInfo may be called more than once per title, therefore:
			self.currPath = actPath
			# Reading Info-Strings with getInfoString does not work with "Umlauts", so use mutagen methods
			self.currentIsVideo = self.checkIsVideo(actPath)
			self.updateMusicInformation(actPath)
			# Karaoke
			try:
				self.buildNewLyricsKaraoke()
			except Exception as e:
				LOG('YampScreen: __evUpdatedInfo new Song: buildNewLyrics: EXCEPT' + str(e), 'err')

	def __evUpdateTags(self):  # next song of a radio station
		path = self.getPlayingPath()
		if streams.isRemote(path) and path == self.currPath:
			self.__evUpdatedInfo()

	def readStreamTags(self, path):
		service = self.session.nav.getCurrentService()
		info = service.info() if service else None
		if info is None:
			return False
		tags = {"title": iServiceInformation.sTagTitle, "artist": iServiceInformation.sTagArtist, "album": iServiceInformation.sTagAlbum, "genre": iServiceInformation.sTagGenre, "date": iServiceInformation.sTagDate}
		return streams.update(path, not self.getServicePosition()[0], **{name: info.getInfoString(tag) or "" for name, tag in tags.items()})

	def streamCoverLoaded(self):  # Enigma2 has saved the picture of the running title in COVER_STREAM
		self.hasStreamCover = True
		if self.infoPath and streams.isRemote(self.infoPath) and self.infoPath == self.getPlayingPath():
			filename = self.searchCoverID3(self.infoPath, self.getCoverPrioList())
			if filename:
				self.coverChanged(filename)

	def buildNewLyricsKaraoke(self):
		foundPrio = LYRICSS_NO
		bgMode = config.plugins.yampmusicplayer.karaokeBg.value
		self.showBgSmall = (bgMode == 'small' or bgMode == 'both') and self.lyricsLineShow
		self.showBgBig = (bgMode == 'big' or bgMode == 'both') and self.lyricsLineShowBig
		try:
			if self.karaokeTimer.isActive():
				self.karaokeTimer.stop()
			self["lyricsLine"].setText('')
			self["lyricsLineBig"].setText('')
			self.oldLyricsText = self.displayLyricsText = ''
			self.oldTiStampMsec90 = -1
			songFilename = self.getPlayingPath()
		except Exception as e:
			songFilename = ''
			LOG('YampScreen: buildNewLyricsKaraoke: Start: EXCEPT' + str(e), 'err')
		timeDataInLyrics = False
		lyrics = self.lyrics = ''
		if not songFilename:
			return
		# search in files
		lyrics, lyricsFileActive, foundPrio = searchLyricsfromFiles(songFilename, foundPrio)
		if lyrics:
			self.lyrics = lyrics
			# check for time data
			try:
				tiStamp, self.tiStampMsec90, self.txtLines = textToList(lyrics)
			except Exception as e:
				LOG('YampScreen: buildNewLyricsKaraoke: textToList: EXCEPT : %s' % (str(e)), 'err')
			if max(self.tiStampMsec90) > 0:
				timeDataInLyrics = True
				self.lyrics = lyrics
			else:
				foundPrio = LYRICSS_NO  # not usable for karaoke
		# search in ID3
		if not timeDataInLyrics:
			lyrics, pixNumLyrics, foundPrio = getLyricsID3(songFilename, foundPrio)
		if lyrics and not timeDataInLyrics:
			self.lyrics = lyrics
			# check for time data
			try:
				tiStamp, self.tiStampMsec90, self.txtLines = textToList(lyrics)
			except Exception as e:
				LOG('YampScreen: buildNewLyricsKaraoke: textToList: EXCEPT : %s' % (str(e)), 'err')
			if max(self.tiStampMsec90) > 0:
				timeDataInLyrics = True
				self.lyrics = lyrics
		# no lyrics found in files or id3
		if not self.lyrics:
			self.oldLyricsText = self.displayLyricsText = _('no lyrics in file or ID3 found (or not activated in configuration)')
			self["lyricsLine"].setText(self.oldLyricsText)
			self["lyricsLineBig"].setText(self.oldLyricsText)
			if self.screenSaverActive:
				self.startKaraokeMaxTimer()
				if self.lyricsLineShow:
					self["lyricsLine"].show()
					if self.showBgSmall:
						self["lyricsLineBackground"].show()
					else:
						self["lyricsLineBackground"].hide()
				if self.lyricsLineShowBig:
					self["lyricsLineBig"].show()
					if self.showBgBig:
						self["lyricsLineBackgroundBig"].show()
					else:
						self["lyricsLineBackgroundBig"].hide()
			return
		try:
			if not timeDataInLyrics:
				# found, but no time data
				if lyricsFileActive:
					self.oldLyricsText = self.displayLyricsText = _('no time data in lyrics file')
				else:
					self.oldLyricsText = self.displayLyricsText = _('no time data in lyrics file (ID3)')
				self["lyricsLine"].setText(self.displayLyricsText)
				self["lyricsLineBig"].setText(self.displayLyricsText)
				if self.screenSaverActive:
					if self.lyricsLineShow:
						self["lyricsLine"].show()
					if self.lyricsLineShowBig:
						self["lyricsLineBig"].show()
					if self.showBgSmall:
						self["lyricsLineBackground"].show()
					if self.showBgBig:
						self["lyricsLineBackgroundBig"].show()
					self.startKaraokeMaxTimer()
				return
		except Exception as e:
			LOG('YampScreen: buildNewLyricsKaraoke: set text no time stamp: EXCEPT: %s' % (str(e)), 'err')
		try:
			if self.screenSaverActive:
				if self.lyricsLineShow:
					self["lyricsLine"].show()
					if self.showBgSmall:
						self["lyricsLineBackground"].show()
					else:
						self["lyricsLineBackground"].hide()
				if self.lyricsLineShowBig:
					self["lyricsLineBig"].show()
					if self.showBgBig:
						self["lyricsLineBackgroundBig"].show()
					else:
						self["lyricsLineBackgroundBig"].hide()
			self.karaokeTimer.start(self.karaokeTime)
		except Exception as e:
			LOG('YampScreen: buildNewLyricsKaraoke: startKaraokeTimer: EXCEPT : %s' % (str(e)), 'err')

	def checkKaraoke(self):
		if self.playerState != STATE_PLAY or not (self.lyricsLineShow or self.lyricsLineShowBig):
			return
		pos = self.getSeekData()[1] - self.lyricsPlayOffsetTime90
		index = next((i for i in range(len(self.tiStampMsec90) - 1, -1, -1) if 0 < self.tiStampMsec90[i] <= pos), -1)
		text = ''
		if index >= 0:
			if self.tiStampMsec90[index] != self.oldTiStampMsec90:
				self.oldTiStampMsec90 = self.tiStampMsec90[index]
				self.startKaraokeMaxTimer()
			if self.karaokeMaxtimeTimer.isActive() or config.plugins.yampmusicplayer.karaokeMaxTime.value == 0:
				text = self.txtLines[index]
		if text != self.oldLyricsText:
			self.oldLyricsText = self.displayLyricsText = text
			self["lyricsLine"].setText(text)
			self["lyricsLineBig"].setText(text)
		for name, showBg in (("lyricsLineBackground", self.showBgSmall), ("lyricsLineBackgroundBig", self.showBgBig)):
			visible = bool(text.strip() and showBg and self.screenSaverActive)
			if bool(self[name].visible) != visible:
				self[name].show() if visible else self[name].hide()

	def karaokeMaxtimeTimeout(self):
		if not self.karaokeTimer.isActive() and config.plugins.yampmusicplayer.karaokeMaxTime.value > 0:
			self.oldLyricsText = ''
			self.displayLyricsText = ''
			self["lyricsLine"].setText('')
			self["lyricsLineBig"].setText('')
			self["lyricsLineBackground"].hide()
			self["lyricsLineBackgroundBig"].hide()

	def startKaraokeMaxTimer(self):
		maxTime = config.plugins.yampmusicplayer.karaokeMaxTime.value * 1000
		if self.karaokeMaxtimeTimer.isActive():
			self.karaokeMaxtimeTimer.stop()
		if maxTime > 0:
			self.karaokeMaxtimeTimer.start(maxTime, True)

	def startcoverScrollTimer(self):
		maxTime = config.plugins.yampmusicplayer.coverScrollTime.value * 1000
		if self.coverScrollTimer.isActive():
			self.coverScrollTimer.stop()
		if maxTime > 0:
			self.coverScrollTimer.start(maxTime, True)

	def __evAudioDecodeError(self):
		currPlay = self.session.nav.getCurrentService()
		sTagAudioCodec = currPlay.info().getInfoString(iServiceInformation.sTagAudioCodec)
		LOG("[YampScreeen: __evAudioDecodeError] audio-codec %s can't be decoded by hardware" % (sTagAudioCodec), 'err')
		self.session.open(MessageBox, _("This Box can't decode %s streams!") % sTagAudioCodec, type=MessageBox.TYPE_INFO, timeout=20)

	def __evVideoDecodeError(self):
		currPlay = self.session.nav.getCurrentService()
		sTagVideoCodec = currPlay.info().getInfoString(iServiceInformation.sTagVideoCodec)
		LOG("[YampScreeen: __evVideoDecodeError] video-codec %s can't be decoded by hardware" % (sTagVideoCodec), 'err')
		self.session.open(MessageBox, _("This Box can't decode %s streams!") % sTagVideoCodec, type=MessageBox.TYPE_INFO, timeout=20)

	def __evPluginError(self):
		currPlay = self.session.nav.getCurrentService()
		message = currPlay.info().getInfoString(iServiceInformation.sUser + 12)
		LOG("[YampScreeen: __evPluginError] %s" % (message), 'err')
		self.session.open(MessageBox, message, type=MessageBox.TYPE_INFO, timeout=20)


# YAMP Main Screen actions
# There are 2 groups of actions, one depends on the active list (filelist, dblist or playlist), the other don't
# List dependent actions:

	def ok(self):
		# screensaver or Fullscreen Video: go back
		if self.screenSaverActive or self.isVideoFullScreen:
			if self.screenSaverActive:
				self.hideScreenSaver()
				if self.playerState < STATE_STOP and self.manKeyScreensaver:
					self.resetScreenSaverTimer()
			if self.isVideoFullScreen:
				self.showYampScreenHideVideo()
			return
		if self.currList == "filelist":
			if self.filelist.canDescent():
				self.currFilePath = self.filelist.getSelection()[0]
				self.filelist.descent()
				self.setLeftContentTitle()
				self.updateLCDInfo()
			else:
				self.addFile()
				self.playlist.moveToIndex(len(self.playlist) - 1)
			self.movedown()
		elif self.currList == "dblist":
			self.dblistActions()
			self.updateLCDInfo()
			self.setLeftContentTitle()
			self.setColorButtons()
			self.checkCoverScroll()
		elif self.currList == "playlist":
			alreadyPlaying = (self.playlist.getPlayingIndex() == self.playlist.getSelectionIndex()) and (self.playerState == STATE_PLAY)
			if not alreadyPlaying:
				self.changeEntry(self.playlist.getSelectionIndex())
			previewVideoManual = self.currentIsVideo and self.videoStartMode == "manual"
			previewVideoImmediate = self.currentIsVideo and self.videoStartMode == "immediate"
			if self.playlist.getPlayingIndex() == self.playlist.getSelectionIndex():
				if not self.screenSaverActive:
					if self.playerState == STATE_PLAY and self.session.nav.getCurrentlyPlayingServiceReference() is not None:
						if not previewVideoManual:
							if alreadyPlaying or previewVideoImmediate:
								self.screenSaverStartTimeout()
							else:
								self.resetScreenSaverTimer()
						else:
							if alreadyPlaying:
								self.hideYampScreenShowVideo()

	def play(self):
		if self.playLongActive:
			self.playLongActive = False
		elif self.currList == "playlist" or self.screenSaverActive or self.specialScreenActive():
			self.switchPlayPause()
		else:
			self.insertAndPlay()

	def insertAndPlay(self, recursive=False):
		lenPlayList = len(self.playlist)
		if self.currList == "dblist":
			self.addDatabaseEntry(insert=True)
		elif self.filelist.canDescent():
			self.insertDir(self.filelist.getFilename(), recursive)
		else:
			self.insertFile()
		if len(self.playlist) > lenPlayList:
			self.playlistChanged()
			self.movedown()
			self.nextEntry()

	def playLong(self):
		self.playLongActive = True
		if self.currList == "filelist" and not self.screenSaverActive and not self.specialScreenActive():
			self.insertAndPlay(recursive=True)

	def switchPlayPause(self):
		if config.plugins.yampmusicplayer.commonPlayPause.value:
			if self.playerState == STATE_PLAY:
				self.setSeekState(self.SEEK_STATE_PAUSE)
				self.playerState = STATE_PAUSE
			elif self.playerState == STATE_PAUSE:
				self.setSeekState(self.SEEK_STATE_PLAY)
				self.playerState = STATE_PLAY
				self.startScreenSaverTimer()
			elif self.playerState == STATE_STOP or self.playerState == STATE_NONE:
				self.changeEntry(self.playlist.getSelectionIndex())
				self.startScreenSaverTimer()
		else:
			self.changeEntry(self.playlist.getSelectionIndex())
			self.startScreenSaverTimer()

	def pause(self):
		if self.playerState == STATE_PLAY:
			self.setSeekState(self.SEEK_STATE_PAUSE)
			if self.seekstate == self.SEEK_STATE_PAUSE:
				self.playerState = STATE_PAUSE
				self.hideScreenSaver()
		elif self.playerState == STATE_PAUSE:
			self.setSeekState(self.SEEK_STATE_PLAY)
			self.playerState = STATE_PLAY
			self.startScreenSaverTimer()

	def blackListConfirmed(self, slidepath, slide, answer):
		if answer:
			try:
				with open(join(slidepath, "blacklist.txt"), "a", encoding="utf-8") as f:
					f.write(slide + "\n")
			except OSError as e:
				LOG(f"YampScreen: blackListConfirmed: {e}", "err")
				self.session.open(MessageBox, _("blacklist file could not be saved"), type=MessageBox.TYPE_INFO, timeout=5)
			self["screenSaver"].removeSlide(slide)
			self.resetSlideTimer()

	def seekOwn(self, key):
		if key == 11:
			self.previousKey()
		elif key == 12:
			self.nextEntry()
		else:
			length = self.getSeekData()[0]
			seek = config.seek
			self.doSeekRelative({
				1: -seek.selfdefined_13.value * 90000, 3: seek.selfdefined_13.value * 90000,
				4: -seek.selfdefined_46.value * 90000, 6: seek.selfdefined_46.value * 90000,
				7: -seek.selfdefined_79.value * 90000, 9: seek.selfdefined_79.value * 90000,
				21: length // 10, 22: -length // 10, 23: length // 5, 24: -length // 5
			}[key])

	def doSeekRelative(self, pts):  # method override from InfoBarGenerics, the service can not jump relatively without a valid position
		length, pos = self.getSeekData()
		seekable = self.getSeek()
		if length > 0 and seekable is not None:
			newPos = int(max(0, min(pos + pts, max(pos, length - 5 * 90000))))  # not over the end, 5 seconds before it
			self.cueTimer.stop()
			if streams.isRemote(self.getPlayingPath()):
				self.streamStarts = (0, self.streamStarts[-1], newPos)
			seekable.seekTo(newPos + (self.cueTrack.start if self.cueTrack else 0))
			self.setClock(newPos, run=self.playerState == STATE_PLAY)
			self.playPosition = -1

	def showDatabaseScreen(self, recursive=False):
		self.showYampScreenHideVideo()
		self.searchFanartConfig = 'off'
		self.hideScreenSaver()
		self.screenSaverManTimer.stop()
		self.dbScreenActive = True
		try:
			self.session.openWithCallback(self.showDbScreenCB, YampDatabaseScreenV33, self.filelist.getFilename(), recursive=recursive)
		except Exception as e:
			LOG('YampScreen: showDatabaseScreen: EXCEPT: %s' % (str(e)), 'err')

	def showDbScreenCB(self):
		self.searchFanartConfig = config.plugins.yampmusicplayer.searchFanart.value
		self.startScreenSaverManTimer()
		self.dbScreenActive = False
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()

	def switchToFileList(self):
		if self.screenSaverActive and self.playerState < STATE_STOP:
			self.prevSlide()
		elif self.currList == "playlist":
			if not config.plugins.yampmusicplayer.screenSaverLeft.value:
				self.hideScreenSaver()
			if self.leftContent == "filelist":
				self.currList = "filelist"
				self.filelist.selectionEnabled(1)
			else:
				self.currList = "dblist"
				self.dblist.selectionEnabled(1)
			self.playlist.selectionEnabled(0)
			self.setColorButtons()
			self.updateLCDInfo()
			self.resetScreenSaverTimer()

	def switchToPlayList(self):
		if self.screenSaverActive:
			self.nextSlide()
		elif self.currList != "playlist" and len(self.playlist) > 0:
			self.currList = "playlist"
			self.filelist.selectionEnabled(0)
			self.dblist.selectionEnabled(0)
			self.playlist.selectionEnabled(1)
			self.checkCoverScroll()
			self.setColorButtons()
			self.updateLCDInfo()
			self.resetScreenSaverTimer()

	def toggleSsBg(self):
		if not self.isVideoFullScreen:
			if self["screenSaver"].refreshPic(test=True) == 0:
				return
			self.ssBackground = not self.ssBackground
			self.setScreensaverBg()

	def toggleRepeat(self):
		if not self.isVideoFullScreen:
			self.repeat = not self.repeat
			self.setRepeatButton()

	def setRepeatButton(self):
		if self.repeat:
			self["repeat"].setPixmapNum(1)
		else:
			self["repeat"].setPixmapNum(0)
		self.updateNextSong()

	def tvActions(self):
		if self.tvLongActive:
			self.tvLongActive = False
		else:
			commonTvRadio = config.plugins.yampmusicplayer.commonTvRadio.value
			if commonTvRadio == 'no' or commonTvRadio == 'TvEndless':
				self.toggleRepeat()
			elif commonTvRadio == 'TvShuffle':
				self.toggleShuffle()

	def tvLongActions(self):
		self.tvLongActive = True
		commonTvRadio = config.plugins.yampmusicplayer.commonTvRadio.value
		if commonTvRadio == 'TvShuffle':
			self.toggleRepeat()
		elif commonTvRadio == 'TvEndless':
			self.toggleShuffle()

	def radioActions(self):
		if self.radioLongActive:
			self.radioLongActive = False
		else:
			commonTvRadio = config.plugins.yampmusicplayer.commonTvRadio.value
			if commonTvRadio == 'no' or commonTvRadio == 'RadioShuffle':
				self.toggleShuffle()
			elif commonTvRadio == 'RadioEndless':
				self.toggleRepeat()

	def radioLongActions(self):
		self.radioLongActive = True
		commonTvRadio = config.plugins.yampmusicplayer.commonTvRadio.value
		if commonTvRadio == 'RadioShuffle':
			self.toggleRepeat()
		elif commonTvRadio == 'RadioEndless':
			self.toggleShuffle()

	def toggleShuffle(self):
		if not self.isVideoFullScreen:
			if self.currList == "playlist" and not self.screenSaverActive:
				self.playlist.shuffleList()
				self.setShuffleButton()
				self.playlistChanged()

	def setShuffleButton(self):
		if self.playlist.isShuffeled:
			self["shuffle"].setPixmapNum(1)
		else:
			self["shuffle"].setPixmapNum(0)

	def setSaverButton(self):
		if self.screenSaverTimer.isActive():
			self["saver"].setPixmapNum(1)
		else:
			self["saver"].setPixmapNum(0)

	def setHelpTexts(self):
		if config.plugins.yampmusicplayer.displayButtonHelp.value:
			commonTvRadio = config.plugins.yampmusicplayer.commonTvRadio.value
			txtRepeat, txtShuffle = "", ""
			if commonTvRadio == 'no':
				txtShuffle = 'Radio'
				txtRepeat = 'TV'
			elif commonTvRadio == 'TvShuffle':
				txtShuffle = 'TV'
				txtRepeat = 'TV L'
			elif commonTvRadio == 'TvEndless':
				txtShuffle = 'TV L'
				txtRepeat = 'TV'
			elif commonTvRadio == 'RadioShuffle':
				txtShuffle = 'Radio'
				txtRepeat = 'Rad L'
			elif commonTvRadio == 'RadioEndless':
				txtShuffle = 'Rad L'
				txtRepeat = 'Radio'
			self["txtRepeat"].setText(txtRepeat)
			self["txtShuffle"].setText(txtShuffle)

			self["txtRepeat"].show()
			self["txtShuffle"].show()
			self["textSaver"].show()
		else:
			self["txtRepeat"].hide()
			self["txtShuffle"].hide()
			self["textSaver"].hide()

	def setColorButtons(self):
		if self.currList == "playlist":
			self["key_blue"].setText(_("Delete Playlist Entry\nClear Playlist"))
		else:
			self["key_blue"].setText('')
		if self.currList == "filelist":
			self["key_red"].setText(_("Database Mode"))
			self["key_green"].setText(_("Add to Playlist\nAdd to PL incl.Subdirs"))
			self["key_yellow"].setText(_("Add to Database\nAdd to DB incl.Subdirs"))
		elif self.currList == "dblist":
			mode = self.dblist.mode
			self["key_red"].setText(_("Filelist Mode"))
			self["key_green"].setText("")
			if mode > MENULIST:
				if mode >= TITLELIST:
					self["key_green"].setText(_("Add to Playlist\nAdd all to Playlist"))
				else:
					self["key_green"].setText(_("Add to Playlist"))
			self["key_yellow"].setText("")
			if mode in (TITLELIST, GENRETITLELIST, SEARCHTITLELIST, SEARCHFILELIST):
				self["key_yellow"].setText(_("Show Album\nShow Artist"))
			elif mode in (ARTISTLIST, GENRELIST, SEARCHARTISTLIST, SEARCHGENRELIST):
				self["key_yellow"].setText(_("Show Albums"))
			elif mode in (ARTISTTITLELIST, SEARCHARTISTTITLELIST):
				self["key_yellow"].setText(_("Show Album"))
			elif mode in (ALBUMTITLELIST, SEARCHALBUMTITLELIST):
				self["key_yellow"].setText(_("Show Artist"))
		else:  # playlist
			repeatMove = config.plugins.yampmusicplayer.playlistMoveMulti.value
			self["key_red"].setText(_('Move Entry Up\nMove Entry Up by %d') % repeatMove)
			self["key_green"].setText(_("Move Entry Down\nMove Entry Down by %d") % repeatMove)
			self["key_yellow"].setText(_("Save Cover\nSave Album Cover"))

	def setLeftContent(self, list):
		if list == "dblist":
			self.leftContent = "dblist"
			self["filelist"].hide()
			self["dblist"].show()
			self.dblist.selectionEnabled(1)
			self.filelist.selectionEnabled(0)
		else:
			self.leftContent = "filelist"
			self["dblist"].hide()
			self["filelist"].show()
			self.filelist.selectionEnabled(1)
			self.dblist.selectionEnabled(0)
		self.setLeftContentTitle()

	def setLeftContentTitle(self):
		if self.leftContent == "filelist":
			layoutFileList = config.plugins.yampmusicplayer.fileListTitleLayout.value
			currFilePath = self.filelist.getDirectoryName() if streams.isFolder(self.currFilePath) else self.currFilePath or ""
			if layoutFileList == 'titleOnly':
				self["leftContentTitle"].setText(_("M u s i c  F i l e s"))
			elif layoutFileList == 'pathOnly':
				self["leftContentTitle"].setText(currFilePath)
			else:
				self["leftContentTitle"].setText(_("Music Files") + '  ' + currFilePath)
		else:
			self["leftContentTitle"].setText(self.dblist.title)

# list independent actions
	def showHelp(self):
		self.hideScreenSaver()
		if self.isVideoFullScreen:
			self.showYampScreenHideVideo()
		if hasattr(HelpableScreen, 'showHelp'):
			HelpableScreen.showHelp(self)  # old method
		else:
			Screen.showHelp(self)  # new method

	def nextEntry(self):
		LOG('YampScreen: nextEntry: Start: specialScreenActive(): %d' % (self.specialScreenActive()), 'all')
		# reset SS background setting
		if config.plugins.yampmusicplayer.resetScreenSaverBg.value:
			self.ssBackground = config.plugins.yampmusicplayer.screenSaverBg.value
			self.setScreensaverBg()
			LOG('YampScreen: nextEntry: reset Screensaver Background to initial setting: %d' % (self.ssBackground), 'all')
		nextEntry = self.playlist.getPlayingIndex() + 1
		if nextEntry < len(self.playlist):  # normal next song
			self.changeEntry(nextEntry)
		elif (len(self.playlist) > 0) and self.repeat:  # last song and repeat: jump to first
			self.changeEntry(0)
		else:  # last song, no repeat
			self.stopEntry()

	def previousKey(self):
		self.previousPressed = True
		self.previousEntry()

	def previousEntry(self):
		LOG('YampScreen: previousEntry: Start: specialScreenActive(): %d' % (self.specialScreenActive()), 'all')
		# reset SS background setting
		if config.plugins.yampmusicplayer.resetScreenSaverBg.value:
			self.ssBackground = config.plugins.yampmusicplayer.screenSaverBg.value
			self.setScreensaverBg()
			LOG('YampScreen: previousEntry: reset Screensaver Background to initial setting: %d' % (self.ssBackground), 'all')
		nextEntry = self.playlist.getPlayingIndex() - 1
		if nextEntry >= 0:
			self.changeEntry(nextEntry)
		elif self.repeat and len(self.playlist):
			self.changeEntry(len(self.playlist) - 1)

	def pagedown(self):
		if not self.screenSaverActive and not self.isVideoFullScreen:
			self[self.currList].pageDown()
			self.checkCoverScroll(moving=True)
			self.updatePlaylistInfo()
			self.updateLCDInfo()
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()
		self.showYampScreenHideVideo()

	def pageup(self):
		if not self.screenSaverActive and not self.isVideoFullScreen:
			self[self.currList].pageUp()
			self.checkCoverScroll(moving=True)
			self.updatePlaylistInfo()
			self.updateLCDInfo()
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()
		self.showYampScreenHideVideo()

	def readSongLengths(self, paths):
		missing = [x for x in dict.fromkeys(paths) if x not in self.songLengths]
		if missing:
			lengths = {}
			con, result = ConnectDatabase()
			if con:
				try:
					for path in missing:
						row = con.execute("SELECT length FROM Titles WHERE filename = ?;", (path,)).fetchone()
						if row:
							lengths[path] = row[0]
				except DatabaseError as e:
					LOG(f"YampScreen: readSongLengths: {e}", "err")
				con.close()
			for path in missing:
				seconds = 0
				for x in (lengths.get(path) or readID3Infos(path)[6]).split(":"):  # "3:45", "1:02:03" or "n/a"
					seconds = seconds * 60 + (int(x) if x.isdigit() else 0)
				self.songLengths[path] = seconds

	def checkCoverScroll(self, moving=False):
		if config.plugins.yampmusicplayer.coverScrollTime.value == 0:
			return
		self.startcoverScrollTimer()
		if moving:
			self.scrollTimer.start(300, True)  # tags and cover are only read when the selection stays on an entry
		else:
			self.showSelectedEntry()

	def showScrolledEntry(self):
		self.showSelectedEntry()
		self.updateLCDInfo()

	def showSelectedEntry(self):
		self.scrollTimer.stop()
		if self.screenSaverActive or self.isVideoFullScreen:
			return
		if self.currList == "playlist":
			sel = self.playlist.getSelection()
			if sel:
				self.updateMusicInformation(sel.getPath(), current=False)
		elif self.currList == "filelist":
			self.updateMusicInformation(self.filelist.getFilename(), current=False)
		else:  # dblist
			sel = self.dblist.getSelection()
			mode = self.dblist.mode
			if sel is None or sel.nav:  # overview
				self.updateMusicInformation(clear=True, current=False)
			elif mode >= TITLELIST or mode == ALBUMLIST:
				self.updateMusicInformation(sel.filename, current=False, isAlbum=mode == ALBUMLIST)

	def moveup(self):
		if not self.screenSaverActive and not self.isVideoFullScreen:
			self[self.currList].up()
			self.updatePlaylistInfo()
			self.checkCoverScroll(moving=True)
			self.updateLCDInfo()
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()
		self.showYampScreenHideVideo()

	def movedown(self):
		if not self.screenSaverActive and not self.isVideoFullScreen:
			self[self.currList].down()
			self.updatePlaylistInfo()
			self.checkCoverScroll(moving=True)
			self.updateLCDInfo()
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()
		self.showYampScreenHideVideo()

	def skipToListbegin(self):
		if not self.isVideoFullScreen:
			if not self.screenSaverActive:
				self[self.currList].moveToIndex(0)
				self.checkCoverScroll(moving=True)
				self.updatePlaylistInfo()
				self.updateLCDInfo()
			self.resetScreenSaverTimer()

	def skipToListend(self):
		if not self.isVideoFullScreen:
			if not self.screenSaverActive:
				self[self.currList].moveToIndex(len(self[self.currList]) - 1)
				self.checkCoverScroll(moving=True)
				self.updatePlaylistInfo()
				self.updateLCDInfo()
			self.resetScreenSaverTimer()

	def clearPlaylistConfirmed(self, answer):
		self.resetScreenSaverTimer()
		if answer:
			self.clearPlaylist()
			self.updatePlaylistInfo()

# Add and Insert methods from YampFileList into PlayList

	def addFile(self):
		f = self.filelist.getFilename()
		if f.lower().endswith(PLAYLIST_EXTENSIONS):
			self.addExtPlaylist(f)
		elif f:
			self.addService(self.filelist.getServiceRef())
			self.playlistChanged()

	def addAllFiles(self):
		refs = [x[0][0] for x in self.filelist.getFileList() if x[0][0] and not x[0][1]]
		for ref in self.splitAlbums([x for x in refs if x.getPath().lower().endswith(".cue") or not x.getPath().lower().endswith(PLAYLIST_EXTENSIONS)]):  # don't copy playlists
			self.addService(ref)

	def findTitles(self, path, recursive):
		extensions = [x for x in MEDIA_EXTENSIONS if x == ".cue" or x not in PLAYLIST_EXTENSIONS]
		return self.splitAlbums(list(YampFileList.findFiles(path, extensions, recursive, additionalExtensions="4098:cue")))

	def splitAlbums(self, refs):  # an audio file with a cue sheet is replaced by its titles
		sheets = {}  # audio file: its titles
		for sheetPath in [x.getPath() for x in refs if x.getPath().lower().endswith(".cue")]:
			tracks = {}
			for trackPath in cueSheets.getTrackPaths(sheetPath):
				tracks.setdefault(getSongFile(trackPath), []).append(trackPath)
			sheets = tracks | sheets
		for ref in refs:
			filename = ref.getPath()
			if len(sheets.get(filename, ())) > 1:
				for trackPath in sheets[filename]:
					yield eServiceReference(4097, 0, trackPath)
			elif not filename.lower().endswith(".cue"):
				yield ref

	def loadServerTitles(self, path, recursive, insert=False, play=False):
		if path != SERVERS:
			self["leftContentTitle"].setText(_("Please wait..."))
			self.filelist.getMediaServers().loadTitles(path, recursive, boundFunction(self.serverTitlesLoaded, insert, play))

	def serverTitlesLoaded(self, insert, play, titles, error):
		if not self.__dict__ or getattr(self, "isClosed", False):  # openATV empties a closed screen, OpenViX does not
			return
		self.setLeftContentTitle()
		for index, (path, name) in enumerate(titles, self.playlist.getPlayingIndex() + 1):
			ref = self.filelist.getRemoteRef(path, name)
			if insert:
				self.insertService(index, ref)
			else:
				self.addService(ref)
		if titles:
			self.playlistChanged()
			if play:
				self.nextEntry()
		else:
			self.session.open(MessageBox, error or _("nothing found"), type=MessageBox.TYPE_INFO, timeout=5)

	def addDir(self, path, recursive=True):
		if streams.isFolder(path):
			self.loadServerTitles(path, recursive)
			return
		for ref in self.findTitles(path, recursive):
			self.addService(ref)

	def insertDir(self, path, recursive=False):
		if streams.isFolder(path):
			self.loadServerTitles(path, recursive, insert=True, play=True)
			return
		for index, ref in enumerate(self.findTitles(path, recursive), self.playlist.getPlayingIndex() + 1):
			self.insertService(index, ref)

	def readExtPlaylist(self, filename):
		ext = splitext(filename)[1].lower()
		plist = self.playlistparsers[ext]().open(filename) if ext in self.playlistparsers else None
		if plist and ext == ".e2pls":
			self.extPlaylistName = splitext(basename(filename))[0]
		return [x.ref for x in plist or []]

	def addExtPlaylist(self, filename):
		add = self.addService if filename.lower().endswith(".cue") else self.playlist.addService  # No layout change for playlists
		for ref in self.readExtPlaylist(filename):
			add(ref)
		self.playlistChanged()

	def insertFile(self):
		f = self.filelist.getFilename()
		index = self.playlist.getPlayingIndex() + 1
		if f.lower().endswith(PLAYLIST_EXTENSIONS):
			self.insertExtPlaylist(f)
		elif f:
			self.insertService(index, self.filelist.getServiceRef())

	def insertExtPlaylist(self, filename):
		insert = self.insertService if filename.lower().endswith(".cue") else self.playlist.insertService
		for index, ref in enumerate(self.readExtPlaylist(filename), self.playlist.getPlayingIndex() + 1):
			insert(index, ref)

	# selected entry of the database list, for categories (artist, album ...) all their titles
	def addDatabaseEntry(self, insert=False):
		sel = self.dblist.getSelection()
		mode = self.dblist.mode
		if sel is None or sel.nav or mode == MENULIST:
			return
		if mode in (PLAYLISTLIST, SEARCHPLAYLISTLIST):
			if insert:
				self.insertExtPlaylist(sel.filename)
			else:
				self.addExtPlaylist(sel.filename)
			return
		titles = [(sel.ref, sel.title, sel.artist)]
		if mode in TITLESOFCATEGORY:
			titlesMode, idName = TITLESOFCATEGORY[mode]
			titles = [(x[12], x[1], x[4]) for x in self.readTitles(titlesMode, getattr(sel, idName))]
		for index, (sref, title, artist) in enumerate(titles, self.playlist.getPlayingIndex() + 1):
			ref = ServiceReference(sref).ref
			if insert:
				self.insertService(index, ref, title, artist)
			else:
				self.addService(ref, title, artist)

# Add and Insert helper methods
	def addService(self, ref, title="", artist=""):
		self.applyLayout(ref, title, artist)
		self.playlist.addService(ref)

	def insertService(self, index, ref, title="", artist=""):
		self.applyLayout(ref, title, artist)
		self.playlist.insertService(index, ref)

	def applyLayout(self, sref, title, artist):
		path = sref.getPath()
		layout = config.plugins.yampmusicplayer.playlistLayout.value
		if layout.startswith("fn") and not isLocalFile(path):  # they have no useful file name
			layout = "tit"
		if layout.startswith("fn"):
			path = basename(path)
			if layout == "fn":
				path = splitext(path)[0]
			sref.setName(path)
		elif layout.startswith("tit"):
			if not title or not artist:
				title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = readID3Infos(path)
			if layout == "tit":
				name = title
			elif layout == "titart":
				name = title + " - " + artist
			else:
				name = artist + " - " + title
			if not name:
				name = splitext(basename(path))[0]
			sref.setName(name)
		else:  # for now no other layout options
			pass

# dblist actions
# For navigation, the dblist maintains its own stack
	def dblistActions(self):
		sel = self.dblist.getSelection()
		if sel is None:
			return
		mode = self.dblist.mode
		index = self.dblist.getSelectionIndex()
		if sel.nav:
			entry = self.popDblistStack()
			self.buildDbMenuList(mode=entry.mode, query=entry.query, menutitle=entry.menutitle, queryString=entry.queryString)
			self.dblist.moveToIndex(entry.selIndex)
		elif mode == MENULIST:
			menu = ((PLAYLISTLIST, _("E x t .  P l a y l i s t s")), (ARTISTLIST, _("A r t i s t s")), (ALBUMLIST, _("A l b u m s")), (TITLELIST, _("T i t l e s")), (GENRELIST, _("G e n r e s")), (DATELIST, _("D a t e s")))
			self.pushDblistStack(index)
			self.buildDbMenuList(mode=menu[index][0], menutitle=menu[index][1])
		elif mode in TITLESOFCATEGORY:
			titlesMode, idName = TITLESOFCATEGORY[mode]
			titles = {
				"artistID": _("Artist") + ":  " + sel.artist,
				"albumID": _("Album") + ":  " + " - ".join(x for x in (sel.album, sel.artist) if x),
				"genreID": _("Genre") + ":  " + sel.genre,
				"dateID": _("Year") + ":  " + sel.date,
			}
			self.pushDblistStack(index)
			self.buildDbMenuList(mode=titlesMode, query=getattr(sel, idName), menutitle=titles[idName])
		else:
			self.addDatabaseEntry()
			self.playlistChanged()
			if mode >= TITLELIST:
				self.movedown()

	def startupChecks(self):
		if self.isOldCustomSkin():
			msg = _('This custom skin most likely has been copied from an old version, and probably is not up-to-date.\n\nIt is recommended to switch to a standard skin and check and revise the custom skin (compare it with the according standard skin)!')
			msgboxType = MessageBox.TYPE_INFO
			self.session.open(MessageBox, msg, type=msgboxType, timeout=30)
		self.checkDatabaseConnection()
		self.loadLastPlaylist()
		if len(self.playlist) > 0:
			if config.plugins.yampmusicplayer.startImmediate.value:  # Start playlist immediate
				self.changeEntry(self.playlist.getSelectionIndex())
				self.startScreenSaverTimer()
			elif self.currList == "playlist":  # show selected songinfos
				self.updateMusicInformation(self.playlist.getSelection().getPath())
		self.showUpgradeInfo()
		self.updatePlaylistInfo()
		self.showCompleteScreen()
		if self.playerState != STATE_PLAY:  # immediate start
			self.showHideVideoPreview(self.TvStart or self.Tv)
		self.updateLCDInfo()
		self.initScreenSaver()
		# Screensaver in Background
		self.setScreensaverBg()
		self.setSaverButton()
		if config.plugins.yampmusicplayer.lastVersionDate.value < VERSIONDATE or config.plugins.yampmusicplayer.showHelpStart.value:
			self.session.openWithCallback(self.helpScreenCB, YampHelpScreenV33)

	def showUpgradeInfo(self):
		messages = []
		setting = config.plugins.yampmusicplayer.searchFanart
		if self.dbUpgradeInfo332 == DB_EMPTY:
			if setting.value != "off":
				messages.append(_("The database is empty. Online-search for fanart-pictures has been deactivated. To get all advantages from the database, think about adding files to it... As long as the online search is deactivated, you will not see this message again!"))
				setting.value = "off"
				setting.save()
				self.searchFanartConfig = setting.value
		elif self.dbUpgradeInfo332 == DB_ERROR:
			messages.append(_("There was an error when upgrading the database. To get all advantages from the new DB options, think about deleting the database and rebuild it by re-inserting all files..."))
		else:
			if self.dbUpgradeInfo331 > 0:
				messages.append(_("DB-Upgrade to V3.3.1:\n%d titles have been updated to the new feature 'Several Albums Greatest Hits separated by Artist possible'.\nPlease check ...") % self.dbUpgradeInfo331)
			if self.dbUpgradeInfo332 == DB_UPGRADED:
				messages.append(_("Database has been upgraded to V3.3.2. ID3-tag AlbumArtist is recognized now. You should rescan at least your Sampler-Albums (various artists) into the database..."))
		if messages:
			self.session.open(MessageBox, "\n\n".join(messages), type=MessageBox.TYPE_INFO, timeout=30)

	def checkDatabaseConnection(self):
		dbPath = join(config.plugins.yampmusicplayer.databasePath.value, "yamp.db")
		con, result = ConnectDatabase()
		if con:
			con.close()
		elif result == 1:
			self.session.open(MessageBox, _('Cannot open database file %s.') % (dbPath), type=MessageBox.TYPE_ERROR, timeout=15)
		else:
			self.session.open(MessageBox, _('Cannot write to database %s. Maybe Read-Only?') % (dbPath), type=MessageBox.TYPE_ERROR, timeout=15)

	def buildDbMenuList(self, mode=None, query=-1, menutitle="", queryString=""):
		con, result = ConnectDatabase()
		if con is None:
			return
		if mode is not None:
			self.dblist.setMode(mode)
			self.dblist.setLines(2 if mode >= TITLELIST else 1)
		mode = self.dblist.mode
		self.dblist.setTitle(menutitle)
		self.dblist.list = []
		try:
			if mode == MENULIST:
				for entry in self.readMainMenu(con):
					self.dblist.append(entry)
			else:
				self.dblist.append(DblistEntryComponent(text=_("[back]"), nav=True))
				if mode in self.dbCache:
					self.dblist.list = self.dbCache[mode][:]
				else:
					entries = self.readCategory(con, mode, query, queryString) if mode < TITLELIST else self.readTitleEntries(con, mode, query, queryString)
					for entry in entries:
						self.dblist.append(entry)
					if mode in (ARTISTLIST, ALBUMLIST, TITLELIST):  # the long ones
						self.dbCache[mode] = self.dblist.list[:]
		except DatabaseError as e:
			LOG(f"YampScreen: buildDbMenuList: {e}", "err")
		con.close()
		self.dblist.updateList()
		if mode != MENULIST and len(self.dblist) > 1:
			self.dblist.moveToIndex(1)
		self.currDblist = DblistStackEntry(mode, query, self.dblist.getSelectionIndex(), menutitle, queryString)  # for refresh after DB changes

	def readMainMenu(self, con):
		artists = "SELECT COUNT (DISTINCT artistShort) FROM Artists;" if config.plugins.yampmusicplayer.dbArtistReduce.value else "SELECT COUNT (*) FROM Artists;"
		menu = (
			(_("Playlists (%d)"), "SELECT COUNT (*) FROM Playlists;"),
			(_("Artists (%d)"), artists),
			(_("Albums (%d)"), "SELECT COUNT (*) FROM Albums;"),
			(_("Titles (%d)"), "SELECT COUNT (*) FROM Titles;"),
			(_("Genres (%d)"), "SELECT COUNT (*) FROM Genres;"),
			(_("Years (%d)"), "SELECT COUNT (*) FROM Dates;"),
		)
		return [DblistEntryComponent(text=text % con.execute(sql).fetchone()[0]) for text, sql in menu]

	def readCategory(self, con, mode, query, queryString):  # playlists, artists, albums, genres and years
		if mode in (PLAYLISTLIST, SEARCHPLAYLISTLIST):
			sql = "SELECT playlist_id, playlist_title, playlist_filename FROM Playlists WHERE playlist_filename LIKE ? ORDER BY upper(playlist_title);"
			return [DblistEntryComponent(titleID=x[0], text=x[1], title=x[1], filename=x[2]) for x in con.execute(sql, (queryString or "%",))]
		if mode in (ARTISTLIST, SEARCHARTISTLIST):
			name = "artistShort" if mode == ARTISTLIST and config.plugins.yampmusicplayer.dbArtistReduce.value else "artist"
			sql = f"SELECT min(Artists.artist_id), Artists.{name}, COUNT (*) FROM Titles INNER JOIN Artists ON Titles.artist_id = Artists.artist_id WHERE Artists.{name} LIKE ? GROUP BY Artists.{name} ORDER BY upper(Artists.{name});"
			return [DblistEntryComponent(text=f"{x[1]} ({x[2]})", artistID=x[0], artist=x[1]) for x in con.execute(sql, (queryString or "%",))]
		if mode in (GENRELIST, SEARCHGENRELIST):
			sql = "SELECT Genres.genre_id, Genres.genre, COUNT (*) FROM Titles INNER JOIN Genres ON Titles.genre_id = Genres.genre_id WHERE Genres.genre LIKE ? GROUP BY Titles.genre_id ORDER BY Genres.genre;"
			return [DblistEntryComponent(text=f"{x[1]} ({x[2]})", genreID=x[0], genre=x[1]) for x in con.execute(sql, (queryString or "%",))]
		if mode in (DATELIST, SEARCHDATELIST):
			sql = "SELECT Dates.date_id, Dates.date, COUNT (*) FROM Titles INNER JOIN Dates ON Titles.date_id = Dates.date_id WHERE Dates.date LIKE ? GROUP BY Titles.date_id ORDER BY Dates.date;"
			return [DblistEntryComponent(text=f"{x[1]} ({x[2]})", dateID=x[0], date=x[1]) for x in con.execute(sql, (queryString or "%",))]
		where, value = {  # albums
			ARTISTALBUMLIST: (self.getSqlArtist(), query),
			GENREALBUMLIST: ("Titles.genre_id = :value", query),
		}.get(mode, ("Albums.album LIKE :value", queryString or "%"))
		sql = f"SELECT Albums.album_id, Albums.album, Artists.artist, min(Titles.filename), COUNT (*) FROM Titles INNER JOIN Albums ON Titles.album_id = Albums.album_id INNER JOIN Artists ON Titles.albumartist_id = Artists.artist_id WHERE {where} GROUP BY Albums.album_id ORDER BY upper(Albums.album);"
		return [DblistEntryComponent(text=f"{x[1]} - {x[2]} ({x[4]})", albumID=x[0], album=x[1], artist=x[2], filename=x[3]) for x in con.execute(sql, {"value": value})]

	def readTitles(self, mode, query=-1, queryString="", con=None):
		conditions = {
			ARTISTTITLELIST: self.getSqlArtist(),
			ALBUMTITLELIST: "Titles.album_id = :value",
			GENRETITLELIST: "Titles.genre_id = :value",
			DATETITLELIST: "Titles.date_id = :value",
			SEARCHTITLELIST: "Titles.title LIKE :value",
			SEARCHFILELIST: "Titles.filename LIKE :value",
			SEARCHARTISTTITLELIST: "Artists.artist LIKE :value",
			SEARCHALBUMTITLELIST: "Albums.album LIKE :value",
		}
		titleId, group = "title_id", ""
		if mode in (ARTISTTITLELIST, GENRETITLELIST, DATETITLELIST, SEARCHARTISTTITLELIST) and config.plugins.yampmusicplayer.titleOnlyOnceInSelection.value:
			titleId, group = "min(title_id)", "GROUP BY upper(title)"
		order = "tracknr, filename" if mode in (ALBUMTITLELIST, SEARCHALBUMTITLELIST) else "upper(title), upper(Albums.album)"
		sql = f"SELECT {titleId}, title, filename, Titles.artist_id, Artists.artist, Titles.album_id, Albums.album, Titles.genre_id, Genres.genre, Titles.date, length, tracknr, sref FROM Titles INNER JOIN Artists ON Titles.artist_id = Artists.artist_id INNER JOIN Albums ON Titles.album_id = Albums.album_id INNER JOIN Genres ON Titles.genre_id = Genres.genre_id WHERE {conditions.get(mode, '1')} {group} ORDER BY {order};"
		rows = []
		ownCon = None
		if con is None:
			con, result = ConnectDatabase()
			ownCon = con
		if con:
			try:
				rows = con.execute(sql, {"value": queryString if queryString else query}).fetchall()
			except DatabaseError as e:
				LOG(f"YampScreen: readTitles: {e}", "err")
		if ownCon:
			ownCon.close()
		return rows

	def readTitleEntries(self, con, mode, query, queryString):
		entries = []
		for x in self.readTitles(mode, query, queryString, con):
			text = ""
			if mode == ALBUMTITLELIST and x[11] > 0:
				text = f"{x[11] // 1000}-{x[11] % 1000}. " if x[11] > 999 else f"{x[11]}. "  # with the number of the CD
			entries.append(DblistEntryComponent(text=text, titleID=x[0], title=x[1], filename=x[2], artistID=x[3], artist=x[4], albumID=x[5], album=x[6], genreID=x[7], genre=x[8], date=x[9], length=x[10], tracknr=x[11], ref=x[12]))
		return entries

	def getSqlArtist(self):
		sql = "Titles.artist_id = :value"
		if config.plugins.yampmusicplayer.dbArtistReduce.value:  # also "Artist feat. Somebody"
			sql = f"({sql} OR Titles.artist_id IN (SELECT artist_id FROM Artists WHERE artistShort = (SELECT artistShort FROM Artists WHERE artist_id = :value)))"
		return sql

	def updateDbMenuList(self):
		self.dbCache = {}
		self.buildDbMenuList(mode=self.currDblist.mode, query=self.currDblist.query, menutitle=self.currDblist.menutitle, queryString=self.currDblist.queryString)

	def pushDblistStack(self, sel):
		self.dbStack.append(DblistStackEntry(mode=self.currDblist.mode, query=self.currDblist.query, selIndex=sel, menutitle=self.currDblist.menutitle, queryString=self.currDblist.queryString))

	def popDblistStack(self):
		return self.dbStack.pop() if self.dbStack else DblistStackEntry(menutitle=_("M u s i c  D a t a b a s e"))

# Methods for reading external playlists (.m3u, .pls, .e2pls) and writing e2pls playlists
	def addPlaylistParser(self, parser, extension):
		self.playlistparsers[extension] = parser

	def calcRemainPlaylist(self):
		if config.plugins.yampmusicplayer.showPlayListLen.value:
			self.totalRemaining = sum(self.playlistLengths[self.playlist.getSelectionIndex():])
			self.calcRemainPlaylistCyclic()

	def calcRemainPlaylistCyclic(self):
		isPlayingSelected = self.playlist.getPlayingIndex() == self.playlist.getSelectionIndex() and self.playerState < STATE_STOP
		self["playLenRem"].setText(self.getTimeText(max(0, self.totalRemaining - (self.playedSec if isPlayingSelected else 0))))

	def getTimeText(self, seconds):
		return "%02d:%02d:%02d" % (seconds // 3600, seconds // 60 % 60, seconds % 60)

	def recalcLenListsComplete(self):
		if config.plugins.yampmusicplayer.showPlayListLen.value:
			paths = [x.getPath() for x in self.playlist.getServiceRefList()]
			self.readSongLengths(paths)
			self.playlistLengths = [self.songLengths[x] for x in paths]
			self["playLen"].setText(self.getTimeText(sum(self.playlistLengths)))
			self.calcRemainPlaylist()

	def loadLastPlaylist(self):
		entries = YampParserE2pls().open(resolveFilename(SCOPE_CONFIG, "yamp.e2pls"))
		if entries:
			for x in entries:
				self.playlist.addService(x.ref)  # No layout change for playlist
			unsorted = YampParserE2pls().open(resolveFilename(SCOPE_CONFIG, "yampsl.e2pls"))
			if unsorted and len(unsorted) == len(entries):
				del self.playlist.shadowList[:]
				for x in unsorted:
					self.playlist.addShadowService(x.ref)
			self.playlist.updateList()
			self.playlist.setCurrentPlaying(max(0, min(config.plugins.yampmusicplayer.lastPlaylistIndex.value, len(self.playlist) - 1)))
			self.playlist.stopService()  # show stop icon
			self.playerState = STATE_STOP  # inhibit screen saver
			self.recalcLenListsComplete()
			self.playlist.isShuffeled = config.plugins.yampmusicplayer.shuffle.value
			self.setShuffleButton()
			self.updateNextSong()
			self.switchToPlayList()
		self.playlistLoaded = True

	def sortPlaylist(self, mode):
		self.playlist.sortList(mode)
		self.setShuffleButton()
		self.playlistChanged()

	def searchPlaylist(self):
		self.virtKeyboardActive = True
		self.session.openWithCallback(self.searchPlaylistCallback, VirtualKeyBoard, title=_("YAMP - Please enter query:"), text=self.lastPlaylistSearch)

	def searchPlaylistCallback(self, choice):
		if choice is not None:
			self.lastPlaylistSearch = choice.lower()
			self.playlist.searchList(self.lastPlaylistSearch)
			self.updatePlaylistInfo()
		self.virtKeyboardActive = False

	def savePlaylist(self, parsers):  # extension: parser
		self.virtKeyboardActive = True
		self.session.openWithCallback(boundFunction(self.savePlaylistCallback, parsers), VirtualKeyBoard, title=_("YAMP - Please enter filename:"), text=self.extPlaylistName)

	def savePlaylistCallback(self, parsers, name):
		self.virtKeyboardActive = False
		if name is None:
			return
		name = name.strip().replace("/", "_") or strftime("%y%m%d-%H%M%S")
		self.extPlaylistName = name
		messages = []
		for extension, parserClass in parsers.items():
			fname = name + extension
			path = join(config.plugins.yampmusicplayer.playlistPath.value, fname)
			parser = parserClass()
			for x in self.playlist.list:
				parser.addService(ServiceReference(x[0]))
			if parser.save(path):
				messages.append(_('Playlist saving as %s failed') % (fname))
			else:
				messages.append(_('Playlist saved as %s') % (fname))
				self.addFileToDb(path)
		self.session.open(MessageBox, "\n".join(messages), type=MessageBox.TYPE_INFO, timeout=7)
		self.filelist.refresh()

	def deletePlaylist(self):
		playlist = self.filelist.getFilename()
		self.session.openWithCallback(boundFunction(self.deletePlaylistConfirmed, playlist), MessageBox, _("Do you really want to delete the file\n%s ?") % playlist, default=False)

	def deletePlaylistConfirmed(self, playlist, answer):
		if answer:
			try:
				remove(playlist)
			except OSError as e:
				self.session.open(MessageBox, _("Deleting failed!\n\n%s") % e, type=MessageBox.TYPE_ERROR, timeout=10)
			self.filelist.refresh()

# More methods for playlists and playlist entries
	def checkSkipShowHideLock(self):  # method override from InfoBarGenerics
		if not self.CheckIfNormalSongStarted():
			return
		if self.seekstate == self.SEEK_STATE_PAUSE:
			self.playlist.pauseService()
			self.playerState = STATE_PAUSE
			if streams.isRemote(self.getPlayingPath()) and self.positionMoves and self.playPosition > 0:  # continues with a jump
				self.streamStarts = (0, self.streamStarts[-1], self.playPosition)
				self.setClock(self.playPosition, run=False)
			else:
				self.setClock(self.getClock(), run=False)
		elif self.seekstate == self.SEEK_STATE_PLAY:
			self.playlist.playService()
			self.playerState = STATE_PLAY
			self.setClock(self.getClock())

	def setClock(self, position, run=True):
		self.clockPosition = position
		self.clockStart = monotonic() if run else 0

	def getClock(self):
		return self.clockPosition + (int((monotonic() - self.clockStart) * 90000) if self.clockStart else 0)

	def doEofInternal(self, playing):
		if playing and self.playerState != STATE_STOP:
			self.isEndReached = True
			self.nextEntry()
		else:
			self.hideScreenSaver()

	def deleteEntry(self):
		if len(self.playlist) == 0:
			return
		index = self.playlist.getSelectionIndex()
		wasPlaying = index == self.playlist.getPlayingIndex() and self.playerState == STATE_PLAY
		self.playlist.deleteService(index)
		self.playlistChanged()
		if len(self.playlist) == 0:
			self.switchToFileList()
		if wasPlaying:
			self.nextEntry()
		self.updateLCDInfo()

	def checkIsVideo(self, filepath):
		if streams.isRemote(filepath):
			return streams.isVideo(filepath)
		return not cueSheets.isTrack(filepath) and splitext(filepath)[1].lower() not in AUDIO_EXTENSIONS

	def insertBlankVideo(self, index):  # index: the title played after it
		self.blankVideoInserted = index
		self.previousIsVideo = False
		self.session.nav.playService(eServiceReference(4097, 0, join(yampDir, "common/blackvideo.mp4")))
		self.blankVideoTimer.start(config.plugins.yampmusicplayer.blankVideoDelay.value, True)

	def stopBlankVideo(self):
		index = self.blankVideoInserted
		if 0 <= index < len(self.playlist):
			self.changeEntry(index)
		elif index >= 0:
			self.stopEntry()

	def changeEntry(self, index):
		self.playedSec = 0
		if not 0 <= index < len(self.playlist):
			return
		newIsVideo = self.checkIsVideo(self.playlist.getServiceRefList()[index].getPath())
		if config.plugins.yampmusicplayer.insertBlankVideo.value and not newIsVideo and self.previousIsVideo and self.blankVideoInserted == -1 and not self.previousPressed:
			self.insertBlankVideo(index)
		else:
			if newIsVideo:
				self.showHideVideoPreview(True)  # changeEntry is video
				self.currentIsVideo = True
				if not self.specialScreenActive():
					# Video Start Mode full or preview
					if self.videoStartMode == "manual":
						self.resetScreenSaverTimer()  # hide SS and Start SS Timer
						self.screenSaverTimer.stop()
						self.setSaverButton()
						if self.isVideoFullScreen:
							self.hideYampScreenShowVideo()  # display Title/Lyrics-Screen
					elif self.videoStartMode == "immediate":
						self.hideYampScreenShowVideo()
						if not self.screenSaverActive:
							self.startScreenSaverTimer()  # self.resetScreenSaverTimer()
					else:  # start video after time
						if self.screenSaverActive:
							self.hideYampScreenShowVideo()
						else:
							self.resetScreenSaverTimer()
			else:
				# Music, no Video
				self.showHideVideoPreview(False)  # changentry music

				if not self.specialScreenActive():
					self.showYampScreenHideVideo()
					if not self.screenSaverActive:
						self.resetScreenSaverTimer()
				self.resetSlideTimer()
			self.previousPressed = False
			self.changeEntryNormal(index)

	def changeEntryNormal(self, index):
		self.blankVideoTimer.stop()
		self.blankVideoInserted = -1
		newRef = self.playlist.getServiceRefList()[index]
		path = newRef.getPath()
		if streams.isPlaylist(path) and path not in streams.addresses:
			self.loadStreamAddress(index, path)
			return
		track = cueSheets.getTrack(path)
		if track or path in streams.addresses:
			newRef = eServiceReference(newRef.type, 0, track.filename if track else streams.addresses[path])
		isSameFile = bool(track and self.cueTrack and track.filename == self.cueTrack.filename and self.playerState < STATE_STOP and not self.isEndReached)
		isFollowing = isSameFile and self.isCueEnd and track.start == self.cueTrack.end  # goes on without a gap
		self.stopCueTimers()
		self.cueTrack = track
		self.isEndReached = False
		self.playlist.setCurrentPlaying(index)
		if not isSameFile:
			currentRef = self.session.nav.getCurrentlyPlayingServiceReference()
			if currentRef is not None and currentRef == newRef:  # would not start again
				self.session.nav.stopService()
			self.hasStreamCover = False
			self.session.nav.playService(newRef)
		self.setSeekState(self.SEEK_STATE_PLAY)
		self.playerState = STATE_PLAY
		self.playlist.playService()
		self.currentIsVideo = self.checkIsVideo(path)
		self.calcRemainPlaylist()
		self.playPosition = -1
		self.stoppedChecks = 0
		self.positionMoves = self.useClock = False
		self.streamStarts = (0,)
		self.setClock(0)
		self.eofbugTimer.start(1000)
		if track and not isFollowing and (track.start or isSameFile):
			self.startCueSeek()
		if isSameFile:
			self.__evUpdatedInfo()  # there is no event without a new service

	def loadStreamAddress(self, index, path):  # an entry of the playlist can be a playlist in the internet too
		self.stopEntry(showTv=False)
		self.playlist.setCurrentPlaying(index)
		self.playlist.updateList()
		loadUrl(self, path, callback=boundFunction(self.streamAddressLoaded, path), fail=boundFunction(self.streamAddressFailed, path))

	def streamAddressLoaded(self, path, response):
		if self.getPlayingPath() == path and self.playerState == STATE_STOP:
			if streams.readAddress(path, response.text):
				self.changeEntry(self.playlist.getPlayingIndex())
			else:
				self.streamAddressFailed(path, "")

	def streamAddressFailed(self, path, errMsg):
		if self.getPlayingPath() == path and self.playerState == STATE_STOP:
			self.showTVservice()
			self.session.open(MessageBox, "\n\n".join(x for x in (_("The stream cannot be played"), errMsg) if x), type=MessageBox.TYPE_INFO, timeout=10)

# Titles of a cue sheet: a part of an audio file
	def stopCueTimers(self):
		self.cueTimer.stop()
		self.cueSeekTimer.stop()
		self.isCueEnd = False
		self.cueSeekChecks = 0

	def startCueSeek(self):
		self.seekToCueStart()
		self.cueSeekChecks = 1
		self.cueSeekTimer.start(200)

	def seekToCueStart(self):
		service = self.session.nav.getCurrentService()
		seek = service.seek() if service else None
		if seek:
			seek.seekTo(self.cueTrack.start)

	def checkCueSeek(self):  # some images ignore a jump right after the start
		length, position = self.getFilePosition()
		if self.cueTrack is None or abs(position - self.cueTrack.start) < 3 * 90000 or self.cueSeekChecks >= 25:
			self.cueSeekTimer.stop()
			self.cueSeekChecks = 0
			self.playPosition = -1
			self.setClock(0, run=self.playerState == STATE_PLAY)
		else:
			if (length or position) and self.cueSeekChecks in (5, 13):
				self.seekToCueStart()
			self.cueSeekChecks += 1

	def cueEnd(self):  # checkEOF() starts the timer again after a pause
		length, position = self.getSeekData()
		if self.cueTrack and length and self.playerState == STATE_PLAY:
			if length - position > 9000:
				self.cueTimer.start((length - position) // 90, True)
			else:
				self.isCueEnd = True
				self.nextEntry()

	def showCompleteScreen(self):
		self["title"].show()
		self["leftContentTitle"].show()
		self["filelist"].show()
		if self.leftContent == "dblist":
			self["filelist"].hide()
			self["dblist"].show()
		else:
			self["filelist"].show()
			self["dblist"].hide()
		self["rightContentTitle"].show()
		self["playlist"].show()
		self["actPlayNumber"].show()
		self.showHideClock()
		self["repeat"].show()
		self["shuffle"].show()
		self["saver"].show()
		self.setHelpTexts()
		self["key_red"].show()
		self["key_green"].show()
		self["key_yellow"].show()
		self["key_blue"].show()

	def showYampScreenHideVideo(self):
		if not self.specialScreenActive():
			self.show()
		self.isVideoFullScreen = False
		if self.screenSaverActive:
			self.showHideClock('SS')
		else:
			self.showHideClock()

	def hideYampScreenShowVideo(self):  # show Video
		if self.specialScreenActive():
			return
		self.hide()
		self.showHideClock("Video")
		self.isVideoFullScreen = True
		autoStartTime = config.plugins.yampmusicplayer.showTimeVideoTitle.value
		self.displayHideLyricsLine()
		if autoStartTime > 0:
			self.session.openWithCallback(self.videoTitleClosedCB, YampVideoTitleV33, self, autoStartTime=autoStartTime)
		else:
			self.session.openWithCallback(self.videoLyricsClosedCB, YampVideoLyricsV33, self)

	def videoTitleClosedCB(self, param):
		if param in ('startupTimerTimeout', 'keyAudio'):
			if self.currentIsVideo:
				self.session.openWithCallback(self.videoLyricsClosedCB, YampVideoLyricsV33, self)
		else:
			self.videoScreenClosed(param)

	def videoScreenClosed(self, param):
		if param in ('keyClose', 'keyOk'):
			self.ok()
		elif param == 'keyUp':
			self.moveup()
		elif param == 'keyDown':
			self.movedown()
		elif param == 'keyMoveTop':
			self.skipToListbegin()
		elif param == 'keyMoveEnd':
			self.skipToListend()
		elif param == 'keyMenu':
			self.showYampScreenHideVideo()
			self.showMenu()
		elif param == 'keyInfo':
			self.showLyrics()

	def videoLyricsClosedCB(self, param):
		if param == 'keyAudio':
			if self.currentIsVideo:
				self.session.openWithCallback(self.videoTitleClosedCB, YampVideoTitleV33, self, 0)
		else:
			self.videoScreenClosed(param)

	def showTVservice(self):
		if self.myOldService is not None and (self.TvAudio or self.Tv):
			self.session.nav.playService(self.myOldService)
			self.showHideVideoPreview(self.TvStart or self.Tv)  # showtvservice

	def stopEntry(self, showTv=True):
		self.stopCueTimers()
		self.cueTrack = None
		self.blankVideoTimer.stop()
		self.blankVideoInserted = -1
		self.eofbugTimer.stop()
		self.gapTimer.stop()
		self.playlist.stopService()
		self.playerState = STATE_STOP
		self.session.nav.stopService()
		self.playedSec = 0
		self.hideScreenSaver()
		self.showYampScreenHideVideo()
		if showTv:
			self.showTVservice()  # stopentry

	def clearPlaylist(self):
		if len(self.playlist) > 0:
			self.stopEntry()
			self.playlist.clear()
			self.setShuffleButton()
			self.switchToFileList()
			self.updateLCDInfo()
			self.playlistChanged()

	def checkEOF(self):  # called every second while a title is active
		if self.blankVideoInserted != -1 or self.playerState != STATE_PLAY:
			return
		length, position = self.getServicePosition()
		if length or position:
			if position == self.playPosition:
				self.stoppedChecks += 1
			else:
				if self.playPosition >= 0 and 0 < position - self.playPosition < 3 * 90000:  # not after a jump
					self.positionMoves = True
				self.stoppedChecks = 0
				self.playPosition = position
			if self.positionMoves:
				self.useClock = False
				# some decoders do not report the end; a short stop in the middle can also be a slow drive
				ended = self.stoppedChecks >= (1 if length and length - position < 3 * 90000 else 10)
			else:
				self.useClock = self.useClock or self.stoppedChecks > 1
				if self.useClock:
					position = min(self.getClock(), length) if length else self.getClock()
				ended = self.getClock() > length + 3 * 90000 if length else self.stoppedChecks >= 10
			if not length and streams.isRemote(self.currPath):
				ended = False  # radio, it can also wait for the network
			if config.plugins.yampmusicplayer.showPlayListLen.value:
				self.playedSec = position // 90000
				self.calcRemainPlaylistCyclic()
			if ended:
				self.isEndReached = True
				self.nextEntry()
			elif self.cueTrack and self.cueTrack.end:
				if length - position < 135000:
					self.cueTimer.start(max(1, (length - position) // 90), True)
			elif not self.stoppedChecks or self.useClock:
				if length and config.plugins.yampmusicplayer.gapCorrection.value and length - position <= 945000 and not self.gapTimer.isActive():  # 90,000 = 1 second; check the last 10.5 seconds
					self.gapTimer.start(100)
		else:
			# Missing position data is not EOF; start a fresh comparison when playback resumes.
			self.playPosition = -1

	def checkGap(self):
		gap = config.plugins.yampmusicplayer.gapCorrection.value
		length, position = self.getSeekData()
		if not length or self.playerState != STATE_PLAY:
			self.gapTimer.stop()  # checkEOF restarts gap detection once valid data is available.
		elif length - position <= gap * 9000 + 4500:  # Add 4500 = 0.05 seconds / software delay.
			self.gapTimer.stop()
			if self.CheckIfNormalSongStarted():
				self.nextEntry()

	def getSeekData(self):
		length, position = self.getServicePosition()
		if self.useClock:
			position = min(self.getClock(), length) if length else self.getClock()
		return (length, position)

	def getServicePosition(self):
		length, position = self.getFilePosition()
		if self.cueTrack and (length or position):
			if self.cueSeekChecks:  # not there yet
				length = position = 0
			else:
				length = max(0, (self.cueTrack.end or length) - self.cueTrack.start)
				position = max(0, position - self.cueTrack.start)
		return (length, position)

	def getFilePosition(self):
		service = self.session.nav.getCurrentService()
		seek = service.seek() if service is not None else None
		if seek is None:
			return (0, 0)
		playLength = seek.getLength()
		playPosition = seek.getPlayPosition()
		if playLength[0] or playPosition[0]:
			return (0, 0)
		position = playPosition[1]
		if len(self.streamStarts) > 1:
			clock = self.getClock()
			position = min((position + x for x in self.streamStarts), key=lambda x: abs(x - clock))
		return (playLength[1], position)

# Yamp Screen Saver
	def initScreenSaver(self, artist=''):
		settings = config.plugins.yampmusicplayer
		mode = settings.screenSaverMode.value
		blankPath = join(yampDir, "saverblank/")
		artworkPath = settings.screenSaverArtworkPath.value
		slideList = []
		blackListPath = ""
		if self.currentIsVideo or mode not in ("standard", "custom", "artwork", "artworkCustom"):
			slidePath = blankPath
		elif mode == "standard":
			slidePath = join(yampDir, "saver/")
		elif mode == "custom":
			slidePath = settings.screenSaverSlidePath.value
		else:  # pictures of the artist, alone or together with the own slideshow
			slidePath = self.getArtistArtDir(artworkPath, artist) if artist else ""
			slideList = self.findSlides(slidePath) if slidePath else []
			blackListPath = artworkPath
			if not slideList:
				slidePath = settings.screenSaverSlidePath.value if mode == "artworkCustom" else join(artworkPath, "Default/")
				blackListPath = slidePath if mode == "artworkCustom" else artworkPath
		if not exists(slidePath):
			slidePath = join(yampDir, "saver/")  # fallback if no images
			blackListPath = ""
		if self.slidePath != slidePath:
			LOG('YampScreen: initScreenSaver: New slidePath: %s artist: %s' % (slidePath, artist), 'all')
			self.slidePath = slidePath
			blackPicture = join(blankPath, "black.png")
			if slidePath == blankPath:
				slideList = [blackPicture]
			else:
				slideList = self.checkBlackList(slideList or self.findSlides(slidePath), blackListPath or slidePath)
				self.sortSlides(slideList)
				if mode == "artworkCustom" and blackListPath == artworkPath:
					slideList = self.addOwnSlides(slideList)
			self["screenSaver"].setList(slideList or [blackPicture], 0, showImmediate=True)

	def findSlides(self, path):
		slides = []
		for directory, directories, files in walk(path):
			directories.sort()
			for name in sorted(files):
				filename = join(directory, name)
				if splitext(name)[1].lower() in COVER_EXTENSIONS and isfile(filename) and stat(filename).st_size > COVER_MINSIZE:
					slides.append(filename)
			if not config.plugins.yampmusicplayer.screenSaverSubDirs.value:
				break
		return slides

	def sortSlides(self, slideList):
		sorting = config.plugins.yampmusicplayer.screenSaverSort.value
		if sorting == 'sortA':
			slideList.sort()
		elif sorting == 'sortZ':
			slideList.sort(reverse=True)
		elif sorting == 'shuffle':
			shuffle(slideList)

	def addOwnSlides(self, artistSlides):  # artist, own, artist, own ... and the rest of the longer list at the end
		ownPath = config.plugins.yampmusicplayer.screenSaverSlidePath.value
		source = (ownPath, config.plugins.yampmusicplayer.screenSaverSubDirs.value)
		if self.ownSlidesSource != source:  # read the directory only once, it may be large
			self.ownSlidesSource = source
			self.ownSlides = self.findSlides(ownPath)
		ownSlides = self.checkBlackList([x for x in self.ownSlides if x not in artistSlides], ownPath)
		self.sortSlides(ownSlides)
		shownSlides = set(self["screenSaver"].getShownSlides())
		start = max((i for i, x in enumerate(ownSlides, 1) if x in shownSlides), default=0)
		ownSlides = ownSlides[start:] + ownSlides[:start]  # go on after the pictures of the last song
		return [x for pair in zip_longest(artistSlides, ownSlides) for x in pair if x]

	def checkBlackList(self, slidelist, basepath):
		blackFilePath = join(basepath, "blacklist.txt")
		if isfile(blackFilePath):
			try:
				blacklist = set(readTextFile(blackFilePath).split("\n"))
				slidelist = [x for x in slidelist if x not in blacklist]
			except OSError as e:
				LOG(f"YampScreen: checkBlackList: {e}", "err")
		return slidelist

	def getArtistArtDir(self, artworkPath, artist):
		subDirArtist = titlecase(sub(r'[/\\.]*', '', self.getArtistAlias(artworkPath, artist)).strip())  # delete / \. from artist for directory
		fullname = join(artworkPath, subDirArtist)
		if subDirArtist and not isdir(fullname) and isdir(artworkPath):
			for subDir in listdir(artworkPath):
				if subDirArtist.lower() == subDir.lower() and isdir(join(artworkPath, subDir)):
					fullname = join(artworkPath, subDir)
					break
		return fullname if subDirArtist else ""

	def getArtistAlias(self, artworkPath, artist):  # line in the file: "name,name of the directory"
		filename = join(artworkPath, "YampArtistReplace.txt")
		if isfile(filename):
			try:
				for line in readTextFile(filename).split("\n"):
					name, separator, alias = line.strip().partition(",")
					if name.lower() == artist.lower():
						return alias.split(",")[0] or artist
			except OSError as e:
				LOG(f"YampScreen: getArtistAlias: {e}", "err")
		return artist

	def resetScreenSaverTimer(self):
		self.hideScreenSaver()
		self.startScreenSaverTimer()

	def startScreenSaverTimer(self):
		if self.screenSaverManOff:
			return
		msecs = config.plugins.yampmusicplayer.screenSaverWait.value * 1000
		if self.screenSaverTimer.isActive() or self.screenSaverActive:
			pass
		elif self.playerState < STATE_STOP and (self.currList == "playlist" or self.currList != "playlist" and config.plugins.yampmusicplayer.screenSaverLeft.value) and msecs > 0:
			self.screenSaverTimer.start(msecs)
		self.setSaverButton()

	def hideScreenSaver(self):
		self.screenSaverActive = False
		self.showHideClock()
		self["lyricsLine"].hide()
		self["lyricsLineBackground"].hide()
		self["lyricsLineBig"].hide()
		self["lyricsLineBackgroundBig"].hide()
		self["screenSaverBackground"].hide()
		self["screenSaver"].hide()
		self.showHideSlideName(False)
		if self.screenSaverTimer.isActive():
			self.screenSaverTimer.stop()
		if self.nextSlideTimer.isActive():
			self.nextSlideTimer.stop()
		self.setSaverButton()
		try:
			self["songInfoBg"].setBoolean(False)
		except Exception as e:
			LOG('YampScreen: hideScreenSaver: self[songInfoBg].setBoolean(False): EXCEPT: %s' % (str(e)), 'err')
		self.updateLCDInfo()

	def screenSaverMaxManOff(self):  # timer-callback
		self.screenSaverManOff = False
		self.startScreenSaverTimer()
		self.setSaverButton()

	def startScreenSaverManTimer(self):
		secs = config.plugins.yampmusicplayer.maxTimeSSoffMan.value - config.plugins.yampmusicplayer.screenSaverWait.value
		if secs < 0:
			secs = 0
		if secs > 0:
			self.screenSaverManTimer.start(secs * 1000, True)
		else:
			self.screenSaverManTimer.stop()

	def keyTextActions(self):
		if self.textLongActive:
			self.textLongActive = False
		else:
			self.lyricsLineShow = not self.lyricsLineShow
			self.lyricsLineShowBig = False
			self.displayHideLyricsLine()

	def keyTextLongActions(self):
		self.textLongActive = True
		self.lyricsLineShowBig = not self.lyricsLineShowBig
		self.lyricsLineShow = False
		self.displayHideLyricsLine()

	def displayHideLyricsLine(self):
		try:
			bgMode = config.plugins.yampmusicplayer.karaokeBg.value
			if not self.lyricsLineShow:
				self["lyricsLine"].hide()
				self["lyricsLineBackground"].hide()
				self["karaoke"].setBoolean(False)
			if not self.lyricsLineShowBig:
				self["lyricsLineBig"].hide()
				self["lyricsLineBackgroundBig"].hide()
				self["karaokeBig"].setBoolean(False)
			self.showBgSmall = (bgMode == 'small' or bgMode == 'both') and self.lyricsLineShow
			self.showBgBig = (bgMode == 'big' or bgMode == 'both') and self.lyricsLineShowBig
			if self.lyricsLineShow or self.lyricsLineShowBig:
				if (self.screenSaverActive or self.isVideoFullScreen) and self.playerState < STATE_STOP:
					if self.lyricsLineShow:
						self["lyricsLine"].setText(self.oldLyricsText)
						self["lyricsLine"].show()
						self["lyricsLineBig"].hide()
						if self.showBgSmall:
							self["lyricsLineBackground"].show()
						else:
							self["lyricsLineBackground"].hide()
					else:
						self["lyricsLineBig"].setText(self.oldLyricsText)
						self["lyricsLineBig"].show()
						if self.showBgBig:
							self["lyricsLineBackgroundBig"].show()
						else:
							self["lyricsLineBackgroundBig"].hide()
						self["lyricsLine"].hide()
						self["lyricsLineBackground"].hide()
					self.startKaraokeMaxTimer()
			self["karaoke"].setBoolean(self.lyricsLineShow)
			self["karaokeBig"].setBoolean(self.lyricsLineShowBig)
		except Exception as e:
			LOG('YampScreen: displayHideLyricsLine: EXCEPT: %s' % (str(e)), 'err')

	def pvrActions(self):
		if self.isVideoFullScreen:
			try:
				self.session.openWithCallback(self.videoTitleClosedCB, YampVideoTitleV33, self)
			except Exception as e:
				LOG('YampScreen: pvrActions: openYampVideoTitleV33: EXCEPT: %s' % (str(e)), 'err')
		elif not self.currentIsVideo or self.videoStartMode != "manual":
			self.showhideScreenSaverMan()

	def showhideScreenSaverMan(self):
		if self.manKeyScreensaver:
			if not (self.screenSaverTimer.isActive() or self.screenSaverActive) and self.playerState < STATE_STOP:
				self.screenSaverManOff = False
				self.startScreenSaverTimer()
			else:
				self.screenSaverManOff = True
				self.startScreenSaverManTimer()
				self.hideScreenSaver()
			self.setSaverButton()

	def coverScrollTimerTimeout(self):
		try:
			if len(self.playlist) == 0:
				return
			path = self.getPlayingPath()
			if path:
				self.updateMusicInformation(path, current=False)
		except Exception as e:
			LOG('YampScreen: coverScrollTimerTimeout: EXCEPT: ' + str(e), 'err')

	def screenSaverStartTimeout(self):
		self.showScreenSaver()
		self.displayHideLyricsLine()
		self.startKaraokeMaxTimer()
		if self.currentIsVideo and not self.isVideoFullScreen:
			self.hideYampScreenShowVideo()
		if self.screenSaverFirstCall:
			self.screenSaverFirstCall = False
			self.resetSlideTimer()
			if config.plugins.yampmusicplayer.screenSaverMode.value == 'custom':
				self.nextSlide()
		else:
			self.nextSlide()

	def specialScreenActive(self):
		return self.lyricsScreenActive or self.configScreenActive or self.dbScreenActive or self.virtKeyboardActive

	def showScreenSaver(self):
		if self.screenSaverManOff or self.specialScreenActive():
			return
		self.showHideClock("SS")
		self.screenSaverActive = True
		self.setSaverButton()
		if self.screenSaverTimer.isActive():
			self.screenSaverTimer.stop()
		self["screenSaverBackground"].show()
		self["screenSaver"].show()
		self.showHideSlideName(True)
		if config.plugins.yampmusicplayer.showInfoBarBg.value:
			self["songInfoBg"].setBoolean(True)
			try:
				if len(self["fanartdownload"].getText()) > 0:
					self["fanartdownload"].show()
					self["downloadBackground"].show()
					self.showFanartNumberDl()
			except Exception as e:
				LOG('YampScreen: showScreenSaver: showInfoBarBg: EXCEPT: %s' % (str(e)), 'err')
		self.updateLCDInfo()

	def nextSlide(self):
		if not self.currentIsVideo:
			self["screenSaver"].showNextPic()
		self.resetSlideTimer()
		self.showHideSlideName(True)

	def prevSlide(self):
		if not self.currentIsVideo:
			self["screenSaver"].showPrevPic()
		self.resetSlideTimer()
		self.showHideSlideName(True)

	def showHideSlideName(self, show):
		mode = config.plugins.yampmusicplayer.displayDiaName.value
		if not show or config.plugins.yampmusicplayer.screenSaverMode.value not in ("custom", "artworkCustom") or mode == 'no':
			self["pathNameSSDia"].hide()
			self["pathNameSSDiaBackground"].hide()
			self["pathNameSSDia"].setText('')
		else:
			if 'path' in mode:
				self["pathNameSSDia"].setText(self["screenSaver"].getCurrentSlide())
			else:
				self["pathNameSSDia"].setText(basename(self["screenSaver"].getCurrentSlide()))
			self["pathNameSSDia"].show()
			if 'bg' in mode:
				self["pathNameSSDiaBackground"].show()

	def resetSlideTimer(self):
		self.nextSlideTimer.stop()
		if self.screenSaverActive and not self.slideShowPaused:
			self.nextSlideTimer.start(config.plugins.yampmusicplayer.screenSaverNextSlide.value * 1000)

	def pausePlaySlideShow(self):
		if self.screenSaverActive and not self.isVideoFullScreen:
			if self.slideShowPaused:
				self.slideShowPaused = False
				self.nextSlide()
			else:
				if self.nextSlideTimer.isActive():
					self.nextSlideTimer.stop()
					self.slideShowPaused = True
		self.setSaverButton()

# Menu key actions
# These actions depend on the active list and/or the current item in the list
# The configuration is always callable
	def showMenu(self):  # Build Menu Entries
		self.hideScreenSaver()
		menu = []
		actSortMode = None
		if self.currList == "playlist":
			actSortMode = self.playlist.getSortMode()
			menu.append((_("Search in Playlist"), "searchplaylist"))
		if self.leftContent == "dblist" and self.currTitle:
			menu.append((_("Search current title"), "searchcurrentsong"))
		if self.leftContent == "dblist" and self.currArtist:
			menu.append((_("Search current artist"), "searchcurrentartist"))
		if self.leftContent == "dblist" and self.currAlbum:
			menu.append((_("Search current album"), "searchcurrentalbum"))
		if self.currList == "playlist":
			if actSortMode != 0:
				menu.append((_("Unsort Playlist"), "unsortplaylist"))
			if actSortMode != 1:
				menu.append((_("Sort Playlist A-Z"), "sortplaylistaz"))
			if actSortMode != 2:
				menu.append((_("Sort Playlist Z-A"), "sortplaylistza"))
			menu.append((_("Save Playlist e2pls"), "saveplayliste2pls"))
			menu.append((_("Save Playlist m3u"), "saveplaylistm3u"))
			menu.append((_("Save Playlist e2pls + m3u"), "saveplaylistboth"))
			if self.playlist.getSelection() and not streams.isRemote(self.playlist.getSelection().getPath()):
				menu.append((_("Search path/filename of current title"), "searchfilename"))
		elif self.currList == "filelist":
			if not self.filelist.isServerFolder():
				menu.append((_("Search path"), "searchfilelist1"))  # paths
				menu.append((_("Search filename"), "searchfilelist2"))  # filenames
			elif self.filelist.getCurrentDirectory() != SERVERS:
				menu.append((_("Search titles"), "searchfilelist2"))
			if self.filelist.getFilename() is not None:
				if self.filelist.getFilename().lower().endswith(PLAYLIST_EXTENSIONS) and not self.filelist.getFilename().lower().endswith(".cue"):
					menu.append((_("Delete playlist"), "deleteplaylist"))
		else:  # database list
			if self.dblist.mode == MENULIST:
				if self.dblist.getSelectionIndex() == 0:  # Playlists
					menu.append((_("Search playlists"), "searchplaylists"))
				elif self.dblist.getSelectionIndex() == 1:  # Artistlist
					menu.append((_("Search artists"), "searchartists"))
					menu.append((_("Delete ALL artist's musicbrainz-ID entries"), "deleteartistmbidallentries"))
				elif self.dblist.getSelectionIndex() == 2:  # Albumlist
					menu.append((_("Search albums"), "searchalbums"))
				elif self.dblist.getSelectionIndex() == 3:  # Titellist
					menu.append((_("Search titles"), "searchsongs"))
					menu.append((_("Search files"), "searchfiles"))
				elif self.dblist.getSelectionIndex() == 4:  # Genrelist
					menu.append((_("Search genres"), "searchgenres"))
				elif self.dblist.getSelectionIndex() == 5:  # Datelist
					menu.append((_("Search dates"), "searchdates"))
			elif self.dblist.mode == ARTISTLIST:
				menu.append((_("Search artists"), "searchartists"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete artist's title entries"), "deleteartistsongentries"))
				menu.append((_("Delete artist's musicbrainz-ID entries"), "deleteartistmbidentries"))
			elif self.dblist.mode in (ALBUMLIST, GENREALBUMLIST, ARTISTALBUMLIST, DATEALBUMLIST):
				menu.append((_("Search albums"), "searchalbums"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete album entries"), "deletealbumsongentries"))
			elif self.dblist.mode == GENRELIST:
				menu.append((_("Search genres"), "searchgenres"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete genre's title entries"), "deletegenresongentries"))
			elif self.dblist.mode == DATELIST:
				menu.append((_("Search dates"), "searchdates"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete date's title entries"), "deletedatesongentries"))
			elif self.dblist.mode == PLAYLISTLIST:
				menu.append((_("Search playlists"), "searchplaylists"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete ext. playlist entry"), "deleteplaylistentry"))
			elif self.dblist.mode >= TITLELIST:
				menu.append((_("Show similar titles"), "showsimilarsongs"))
				menu.append((_("Search titles"), "searchsongs"))
				menu.append((_("Search files"), "searchfiles"))
				menu.append((_("Jump to entry"), "jumptoentry"))
				menu.append((_("Delete title entry"), "deletesongentry"))
			menu.append((_("Compact music database"), "compactdatabase"))
			menu.append((_("Clear music database"), "cleardatabase"))
		menu.append((_("Edit Configuration"), "config"))

		if len(menu) > 1:
			if self.currList == "playlist":
				self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_("Playlist actions"), list=menu)
			elif self.currList == "filelist":
				self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_("Filelist actions"), list=menu)
			else:  # database list
				self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_("Database actions"), list=menu)
		else:
			self.config()

	def menuCallback(self, choice):
		if choice is None or choice[1] != "config":  # no Screensaver start in config
			if not self.currentIsVideo or self.videoStartMode != "manual":
				self.resetScreenSaverTimer()
		actions = {
			"searchfilelist1": self.searchFilelist1,
			"searchfilelist2": self.searchFilelist2,
			"unsortplaylist": boundFunction(self.sortPlaylist, 0),
			"sortplaylistaz": boundFunction(self.sortPlaylist, 1),
			"sortplaylistza": boundFunction(self.sortPlaylist, 2),
			"searchplaylist": self.searchPlaylist,
			"saveplayliste2pls": boundFunction(self.savePlaylist, {".e2pls": YampParserE2pls}),
			"saveplaylistm3u": boundFunction(self.savePlaylist, {".m3u": YampParserM3u}),
			"saveplaylistboth": boundFunction(self.savePlaylist, {".e2pls": YampParserE2pls, ".m3u": YampParserM3u}),
			"searchfilename": self.getPlaylistFile,
			"deleteplaylist": self.deletePlaylist,
			"jumptoentry": self.jumpToEntry,
			"deleteartistsongentries": boundFunction(self.askDeleteTitles, "artist", "artistID", _("Do you really want to delete all titles of artist %s from database?")),
			"deletealbumsongentries": boundFunction(self.askDeleteTitles, "album", "albumID", _("Do you really want to delete all titles of album %s from database?")),
			"deletegenresongentries": boundFunction(self.askDeleteTitles, "genre", "genreID", _("Do you really want to delete all titles of genre %s from database?")),
			"deletedatesongentries": boundFunction(self.askDeleteTitles, "date", "dateID", _("Do you really want to delete all titles of date %s from database?")),
			"deleteartistmbidentries": self.deleteArtistMbid,
			"deleteartistmbidallentries": self.deleteArtistMbidAll,
			"deleteplaylistentry": self.deletePlaylistEntry,
			"deletesongentry": self.deleteSongEntry,
			"showsimilarsongs": self.showSimilarSongs,
			"searchsongs": boundFunction(self.searchDatabase, SEARCHTITLELIST),
			"searchfiles": boundFunction(self.searchDatabase, SEARCHFILELIST),
			"searchplaylists": boundFunction(self.searchDatabase, SEARCHPLAYLISTLIST),
			"searchartists": boundFunction(self.searchDatabase, SEARCHARTISTLIST),
			"searchalbums": boundFunction(self.searchDatabase, SEARCHALBUMLIST),
			"searchgenres": boundFunction(self.searchDatabase, SEARCHGENRELIST),
			"searchdates": boundFunction(self.searchDatabase, SEARCHDATELIST),
			"searchcurrentsong": boundFunction(self.showSearchResult, SEARCHTITLELIST, self.currTitle, self.currTitle),
			"searchcurrentartist": boundFunction(self.showSearchResult, SEARCHARTISTTITLELIST, self.currArtist, self.currArtist),
			"searchcurrentalbum": boundFunction(self.showSearchResult, SEARCHALBUMTITLELIST, self.currAlbum, self.currAlbum),
			"compactdatabase": self.compactDatabase,
			"cleardatabase": self.clearDatabaseFromMenu,
			"config": self.config,
		}
		if choice:
			actions[choice[1]]()

	def getPlaylistFile(self):
		sel = self.playlist.getSelection()
		songpath = cueSheets.getSheetPath(sel.getPath()) if sel else ""
		if not songpath:
			return
		if not isfile(songpath):
			self.session.open(MessageBox, _("file %s not existing or not reachable") % (songpath), type=MessageBox.TYPE_INFO)
			return
		self.currFilePath = join(dirname(songpath), "")
		self.filelist.changeDir(self.currFilePath, select=songpath)
		self.setLeftContent("filelist")
		self.switchToFileList()

	def config(self):
		self.hideScreenSaver()
		self.previousCalcLenLists = config.plugins.yampmusicplayer.showPlayListLen.value
		self.screenSaverManTimer.stop()
		self.configScreenActive = True
		if config.plugins.yampmusicplayer.searchFanart.value != 'always':
			self.previousFanartDLconfig = config.plugins.yampmusicplayer.searchFanart.value
		self.session.openWithCallback(self.configFinished, YampConfigScreenV33, self, self.videoPreviewOn)

	def writeLcdConfirmed(self, answer):
		if answer:  # overwrite ok
			if self.par1 and writeLcd():
				self.msgWriteLcdFilesFailed('YampLCD.xml')
			if self.par2 and writeLcdRunning():
				self.msgWriteLcdFilesFailed('YampLcdRunning.xml')

	def configFinished(self, noChange, skinChanged, dbPathChanged, lcdChanged, lcdXmlChanged, lcdRunningChanged):
		if dbPathChanged:
			prepareDatabase()
			self.dbStack = []
			self.currDblist = DblistStackEntry(menutitle=_("M u s i c  D a t a b a s e"))
		self.updateDbMenuList()
		self.setLeftContentTitle()
		msg1 = ""
		if skinChanged:
			msg1 = _('Skin')
			config.plugins.yampmusicplayer.yampSkin.save()
		if lcdChanged:
			msg1 = _('Box-Display')
		if skinChanged or lcdChanged:
			msg = msg1 + _(" changed, Yamp restart required to apply new selection\n\nDo you want to close Yamp now?")
			self.session.openWithCallback(self.exitConfirmed, MessageBox, msg, timeout=15, default=False)
		if lcdXmlChanged or lcdRunningChanged:
			msgStart = _('to activate the new configuration for the Box-Display, ')
			msgEnd = _('\n\nwill be overwritten.\n\nDo you agree?')
			f1, f2, msg = "", "", ""
			if lcdXmlChanged:
				f1 = getSkinFile("YampLCD.xml")
				msg = msgStart + _('the file\n\n%s') % (f1) + msgEnd
			if lcdRunningChanged:
				f2 = getSkinFile("YampLcdRunning.xml")
				msg = msgStart + _('the file\n\n%s') % (f2) + msgEnd
			if lcdXmlChanged and lcdRunningChanged:
				msg = msgStart + _('the files\n\n%s\nand\n%s') % (f1, f2) + msgEnd
			self.par1 = lcdXmlChanged
			self.par2 = lcdRunningChanged
			self.session.openWithCallback(self.writeLcdConfirmed, MessageBox, msg, timeout=10, default=False)
		self.searchFanartConfig = config.plugins.yampmusicplayer.searchFanart.value
		if self.previousCalcLenLists != config.plugins.yampmusicplayer.showPlayListLen.value:
			if config.plugins.yampmusicplayer.showPlayListLen.value:
				self.recalcLenListsComplete()
				self["playLen"].show()
				self["txtPlayLen"].show()
				self["playLenRem"].show()
				self["txtPlayLenRem"].show()
			else:
				self["playLen"].hide()
				self["txtPlayLen"].hide()
				self["playLenRem"].hide()
				self["txtPlayLenRem"].hide()
		self.configScreenActive = False
		self.initScreenSaver(artist=self.currArtist)
		self.startScreenSaverTimer()
		self.setHelpTexts()
		self.infoBarNaReplace = INFOBARTEXTLIST[int(config.plugins.yampmusicplayer.displayUnknown.value)]
		self.lyricsPlayOffsetTime90 = config.plugins.yampmusicplayer.lyricsPlayOffsetTime.value * 90
		if config.plugins.yampmusicplayer.displaySkinname.value:
			self["actskin"].show()
		else:
			self["actskin"].hide()
		if self.logpath != config.plugins.yampmusicplayer.debugPath.value:
			self.setLogFiles()
		self.memlog = config.plugins.yampmusicplayer.yampDebugMemory.value
		self.videoStartMode = config.plugins.yampmusicplayer.videoAutoFull.value
		fanarttvpersonal = config.plugins.yampmusicplayer.fanarttvPersonal.value.strip()
		if '1234567890abcdef' in fanarttvpersonal or 'abcdef7890' in fanarttvpersonal:  # the example of the setting
			fanarttvpersonal = ''
		if len(fanarttvpersonal) in (0, 32) and self.fanarttvPersonalApikey != fanarttvpersonal:
			self.fanarttvPersonalApikey = fanarttvpersonal
			try:
				if fanarttvpersonal:
					with open(FANARTTVPERSAPIFILE, "w") as f:
						f.write(fanarttvpersonal)
				elif isfile(FANARTTVPERSAPIFILE):
					remove(FANARTTVPERSAPIFILE)
			except OSError as e:
				LOG(f"YampScreen: configFinished: personal api key: {e}", "err")
		self.startScreenSaverManTimer()
		if self.screenSaverActive:
			if config.plugins.yampmusicplayer.showInfoBarBg.value:
				try:
					self["songInfoBg"].setBoolean(True)
				except Exception:
					LOG('YampScreen: configFinished: self[songInfoBg].setBoolean(True): EXCEPT', 'err')
			else:
				try:
					self["songInfoBg"].setBoolean(False)
				except Exception:
					LOG('YampScreen: configFinished: self[songInfoBg].setBoolean(False): EXCEPT', 'err')
		config.plugins.yampmusicplayer.yampShowTV.save()
		self.setTVOptions()
		if noChange:
			return
		self.repeat = config.plugins.yampmusicplayer.repeatPlaylistAtEnd.value
		self.setRepeatButton()
		# Screensaver in Background
		self.ssBackground = config.plugins.yampmusicplayer.screenSaverBg.value
		self.setScreensaverBg()

	def msgWriteLcdFilesFailed(self, which):
		filename = getSkinFile(which)
		msg = _('Box display configuration file\n\n%s\n\ncould not be written!\n\nWrite protected? Wrong format?\n\nIf not corrected, changes will be lost...') % (filename)
		self.session.open(MessageBox, msg, type=MessageBox.TYPE_ERROR, timeout=30)
# -------------------- Update methods for title info and cover

	def updateMusicInformation(self, path="", clear=False, current=True, isAlbum=False, isChanged=False):
		title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = readID3Infos(path)
		if current:
			self.currTitle = title
			self.currArtist = artist
			self.currAlbum = album
			self.currLength = length
			self.currTracknr = tracknr
			self.currGenre = genre
			self.currBitRate = strBitrate
			self.currYear = date[:4]
			self.currDate = date
		self.updateSingleMusicInformation("songtitle", "" if isAlbum else title)
		self.updateSingleMusicInformation("artist", artist)
		self.updateSingleMusicInformation("album", album)
		self.updateSingleMusicInformation("year", date[:4])
		self.updateSingleMusicInformation("genre", genre)
		self.updateSingleMusicInformation("bitRate", strBitrate)
		self.updatePlaylistInfo()
		newCover = isChanged or path != self.infoPath
		self.infoPath = path
		if current:
			self.previousIsVideo = self.currentIsVideo
		if clear:
			self["coverArt"].showDefaultCover()
		elif newCover:
			self.updateCover(artist, album, title, path)
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'running':
			self.updateLCDText(title + ' - ' + artist + ' - ' + album, 1)
		else:
			self.updateLCDText(title, 1)
			self.updateLCDText(artist, 2)
			self.updateLCDText(album, 3)
		if current and not clear and not self.currentIsVideo and artist != 'n/a' and config.plugins.yampmusicplayer.screenSaverMode.value in ("artwork", "artworkCustom"):
			self.initScreenSaver(artist)
			if not streams.isRemote(path):  # only for the artists of the database
				self.getArtistPics(artist)

	def updateSingleMusicInformation(self, name, info):
		info = info.replace('n/a', self.infoBarNaReplace)
		if self[name].getText() != info:
			self[name].setText(info)

	def coverChanged(self, filename):
		LOG('YampScreen: coverChanged: Start: filename: %s pixnum: %d' % (filename, self.pixNumCover), 'all')
		num = self.pixNumCover % COVERS_NO
		if num == 0:
			LOG('YampScreen: coverChanged: default cover', 'all')
			self["coverArt"].showDefaultCover()
			name, pix = self.getCoverArtFile()
			if self.lyricsScreenActive:
				self.coverChangedLyrics = True  # for Lyrics
			self.createLcdCoverImage(getSkinFile("no_coverArt.png"))
			return
		self["coverArt"].showCoverArt(filename)
		name, pix = self.getCoverArtFile()
		if self.lyricsScreenActive:
			self.coverChangedLyrics = True  # for Lyrics
		if num in (COVERS_ONLINE, COVERS_APPLE):
			self.saveCoverAuto(name)
		self.createLcdCoverImage(name)

	def createLcdCoverImage(self, picFile):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		if lcdMode == 'off' or lcdMode == 'running':
			return
		if 'cover' in lcdMode:
			mode = {'bw': "L", 'bwt': "LA", 'color': "RGB"}.get(config.plugins.yampmusicplayer.lcdCoverColor.value, "RGBA")
			size = config.plugins.yampmusicplayer.lcdCoverSize.value
			try:
				with Image.open(picFile) as im:
					im.convert(mode).resize((size, size)).save('/tmp/coverlcd.png')
			except (OSError, ValueError) as e:  # broken picture
				LOG(f"YampScreen: createLcdCoverImage: {picFile}: {e}", "err")
		self.summaries.setCover()
		self.updateLCDInfo()

	def saveCoverAuto(self, srcpath):
		mode = config.plugins.yampmusicplayer.saveCover.value
		if mode == '0' or not srcpath or not isfile(getSongFile(self.infoPath)):
			return
		ext = splitext(srcpath)[1]
		directory = dirname(self.infoPath)
		name = splitext(basename(self.infoPath))[0]
		existing = [] if mode in ('titleAlways', 'albumAlways') else self.fileListByExt(directory, COVER_EXTENSIONS)
		if mode == 'titleNoTitle':
			existing = [x for x in existing if splitext(x)[0].lower().strip() == name.lower().strip()]
		elif mode == 'albumNoAlbum':
			existing = [x for x in existing if self.getAlbumCoverRank(x) is not None]
		if not existing:
			destination = join(directory, (name if mode.startswith('title') else 'albumcover') + ext)
			try:
				copyfile(srcpath, destination)
			except OSError as e:
				LOG(f"YampScreen: saveCoverAuto: {e}", "err")

# Look for cover in ID3 tag (mp3/mp4/m4a/flac/ogg), in current directory, albumCover in current directory, search cover online, if enabled
	def updateCover(self, artist, album, title, path=""):
		self.coverFoundPrio = COVERS_NO
		self.pixNumCover = COVERS_NO
		self.requestNum += 1
		if self.playerState == STATE_STOP and artist == album == title == path == "":
			self.coverChanged("")
			return
		prioList = self.getCoverPrioList()
		LOG('YampScreen: UpdateCover prioList: %s' % (prioList), 'spe')
		filename = self.searchCoverID3(path, prioList)
		filename = self.searchCoverDirectory(path, filename, prioList)
		LOG('YampScreen: updateCover: call coverChanged: filename: %s' % (filename), 'spe')
		self.coverChanged(filename)
		self.searchCoverOnline(artist, album, title, prioList)

	def getCoverPrioList(self):
		settings = config.plugins.yampmusicplayer
		return [x.value for x in (settings.prioCover1, settings.prioCover2, settings.prioCover3, settings.prioCover4, settings.prioCover5)]

	# Search cover at deezer.com and apple.com
	def searchCoverOnline(self, artist, album, title, prioList):
		if not artist or artist == "n/a" or self.checkIsVideo(self.infoPath) and not config.plugins.yampmusicplayer.searchGoogleCoverVideo.value:
			self.askServerCover(self.requestNum)
			return
		sources = {}
		for prio, value in enumerate(prioList, 1):
			for source in COVER_SOURCES.get(value, ()):
				sources.setdefault(source, prio)
		names = [(kind, name) for kind, name in (("album", album), ("track", title)) if name and name != "n/a"]
		self.askCoverSource(artist, self.requestNum, [(prio, source, *x) for source, prio in sources.items() if prio <= self.coverFoundPrio for x in names])

	def askCoverSource(self, artist, requestNum, searches):
		if searches:
			prio, source, kind, name = searches[0]
			if source == "deezer":
				url = f"https://api.deezer.com/search/{kind}"
				params = {"q": f"{artist} {name}", "limit": 10}
			else:
				url = "https://itunes.apple.com/search"
				params = {"term": f"{artist} {name}", "entity": "album" if kind == "album" else "song", "limit": 10}
				country = config.osd.language.value[-2:].upper()
				if country in APPLE_COUNTRIES:
					params["country"] = country
			callback = boundFunction(self.coverSourceFound, artist, requestNum, searches)
			loadUrl(self, url, params=params, callback=callback, fail=boundFunction(self.coverSourceFailed, artist, requestNum, searches))

		else:
			self.askServerCover(requestNum)

	def askServerCover(self, requestNum):  # last chance, some servers send the same symbol for every title
		url = streams.getCover(self.infoPath)
		if url and self.coverFoundPrio == COVERS_NO:
			loadUrl(self, url, callback=boundFunction(self.serverCoverLoaded, requestNum))

	def serverCoverLoaded(self, requestNum, response):
		if self.requestNum == requestNum and self.coverFoundPrio == COVERS_NO:
			filename = self.savePicture(response.content, "server", self.infoPath)
			if filename:
				self.pixNumCover = COVERS_ALB
				self.coverChanged(filename)

	def savePicture(self, data, name, path):  # "": broken picture
		filename = f"/tmp/.coverart{name}{self.coverIndex}.jpg"
		try:
			with Image.open(BytesIO(data)) as img:
				img.draft("RGB", (600, 450))  # large pictures need less memory and time
				img.thumbnail((600, 450), Image.LANCZOS)
				img.convert("RGB").save(filename, format="jpeg", quality=85)
			self.coverIndex = (self.coverIndex + 1) % COVER_MAXINDEX
		except Exception as e:  # Pillow has many different ones for broken pictures
			LOG(f"YampScreen: savePicture: {path}: {e}", "err")
			filename = ""
		return filename

	def getCoverEntries(self, source, kind, data):  # address of the picture, artist, album or title
		if source == "deezer":
			entries = [(x.get("cover_big") or x.get("album", {}).get("cover_big"), x.get("artist", {}).get("name"), x.get("title")) for x in data.get("data", [])]
		else:
			nameKey = "collectionName" if kind == "album" else "trackName"
			entries = [((x.get("artworkUrl100") or "").replace("/100x100bb.", "/500x500bb."), x.get("artistName"), x.get(nameKey)) for x in data.get("results", [])]
		return entries

	def coverSourceFound(self, artist, requestNum, searches, response):
		if self.requestNum != requestNum:
			return  # another title in the meantime
		prio, source, kind, name = searches[0]
		try:
			entries = self.getCoverEntries(source, kind, response.json())
		except ValueError as e:
			self.coverSourceFailed(artist, requestNum, searches, str(e))
			return
		for url, entryArtist, entryName in entries:
			if url and isSameName(entryArtist or "", artist) and isSameName(entryName or "", name):
				filename = "/tmp/.coverartonline%s.jpg" % self.coverIndex
				self.coverIndex = (self.coverIndex + 1) % COVER_MAXINDEX
				callback = boundFunction(self.coverDownloadFinished, filename, prio, requestNum, COVERS_APPLE if source == "apple" else COVERS_ONLINE)
				loadUrl(self, url, filename, callback=callback, fail=boundFunction(self.coverSourceFailed, artist, requestNum, searches))
				break
		else:
			self.askCoverSource(artist, requestNum, searches[1:])

	def coverSourceFailed(self, artist, requestNum, searches, errMsg):
		source = searches[0][1]
		LOG(f"YampScreen: coverSourceFailed: {source}: {errMsg}", "err")
		if self.requestNum == requestNum:
			self.askCoverSource(artist, requestNum, [x for x in searches if x[1] != source])

	def coverDownloadFinished(self, filename, prio, requestNum, number, result):
		if self.requestNum == requestNum and prio <= self.coverFoundPrio:
			self.pixNumCover = number
			self.coverFoundPrio = prio
			self.coverChanged(filename)

	def searchCoverID3(self, path, prioList):
		filename = ''
		if 'coverID3' not in prioList:
			return filename
		pictures = []  # type 3 is the front cover
		number = COVERS_NO
		ext = getSongExtension(path)
		isRemote = streams.isRemote(path)
		path = getSongFile(path)
		try:
			if isRemote:
				number = {".flac": COVERS_FLAC, ".m4a": COVERS_M4A, ".mp4": COVERS_MP4, ".ogg": COVERS_OGG}.get(ext, COVERS_MP3)
				if self.hasStreamCover and self.infoPath == self.getPlayingPath():
					with open(COVER_STREAM, "rb") as f:
						pictures = [(3, f.read())]
			elif ext == ".mp3":
				number = COVERS_MP3
				pictures = [(x.type, x.data) for x in ID3(path).getall("APIC")]
			elif ext in (".mp4", ".m4a"):
				number = COVERS_MP4 if ext == ".mp4" else COVERS_M4A
				pictures = [(3, bytes(x)) for x in MP4(path).get("covr", [])]
			elif ext == ".flac":
				number = COVERS_FLAC
				pictures = [(x.type, x.data) for x in FLAC(path).pictures]
			elif ext == ".ogg":
				number = COVERS_OGG
				pictures = [(x.type, x.data) for x in (Picture(b64decode(y)) for y in OggVorbis(path).get("metadata_block_picture", []))]
		except Exception as e:  # no tag or a broken one
			LOG(f"YampScreen: searchCoverID3: {path}: {e}", "spe")
		for pictype, data in sorted(pictures, key=lambda x: x[0] != 3):
			filename = self.savePicture(data, "id3_", path)
			if not filename:
				continue
			self.pixNumCover = number
			self.coverFoundPrio = prioList.index('coverID3') + 1
			break
		return filename

	def searchCoverDirectory(self, path, fullname, prioList):  # pictures in the directory of the title
		if streams.isRemote(path):
			return fullname
		files = None
		for source, number, prefix in (("coverDirTitle", COVERS_TITLE, "dirtitle"), ("coverAlbum", COVERS_ALB, "album"), ("coverDirAny", COVERS_DIRANY, "dirany")):
			if source not in prioList or self.coverFoundPrio < prioList.index(source) + 1:
				continue  # not wanted or already found with higher priority
			directory = dirname(path)
			if files is None:
				files = self.fileListByExt(directory, COVER_EXTENSIONS, COVER_MINSIZE)
			if source == "coverDirTitle":
				name = splitext(basename(path))[0].lower().strip()
				found = [x for x in files if splitext(x)[0].lower().strip() == name]
			elif source == "coverAlbum":
				found = sorted((x for x in files if self.getAlbumCoverRank(x) is not None), key=self.getAlbumCoverRank)
			else:  # the covers of the album have their own priority
				found = [x for x in files if "coverAlbum" not in prioList or self.getAlbumCoverRank(x) is None]
			if found:
				filename = f"/tmp/.coverart{prefix}{self.coverIndex}{splitext(found[0])[1]}"
				try:
					copyfile(join(directory, found[0]), filename)
				except OSError as e:
					LOG(f"YampScreen: searchCoverDirectory: {e}", "err")
					continue
				self.coverIndex = (self.coverIndex + 1) % COVER_MAXINDEX
				self.pixNumCover = number
				self.coverFoundPrio = prioList.index(source) + 1
				fullname = filename
		return fullname

	def getAlbumCoverRank(self, filename):  # position in the list of the usual names, None: not the cover of an album
		name = splitext(filename)[0].lower().strip()
		if name.startswith("albumcover"):
			name = "albumcover"
		return ALBUMCOVERNAMES.index(name) if name in ALBUMCOVERNAMES else None

	def fileListByExt(self, path, extensions, minSize=0):
		try:
			with scandir(path or "/") as entries:
				return sorted(x.name for x in entries if splitext(x.name)[1].lower() in extensions and x.is_file() and x.stat().st_size >= minSize)
		except OSError:
			return []

	def showLyrics(self):
		if self.infoLongActive:
			self.infoLongActive = False
			return
		if not self.currentIsVideo or config.plugins.yampmusicplayer.showLyricsOnVideo.value:
			self.hideScreenSaver()
			self.screenSaverManTimer.stop()
			self.lyricsScreenActive = True
			self.session.openWithCallback(self.showLyricsCB, YampLyricsScreenV33, self, self.videoPreviewOn)

	def showLyricsCB(self):
		self.startScreenSaverManTimer()
		self.coverChangedLyrics = False
		self.lyricsScreenActive = False
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()

	def getCoverArtFile(self):
		self.coverArtFile = self["coverArt"].getFileName()
		return self.coverArtFile, self.pixNumCover % COVERS_NO

	def updatePlaylistInfo(self):
		if len(self.playlist):
			self["actPlayNumber"].setText(str(self.playlist.getSelectionIndex() + 1) + ' / ' + str(len(self.playlist)))
			self.calcRemainPlaylist()
		else:
			self["actPlayNumber"].setText('0 / 0')

# --------------------- Box display methods
	def updateLCDInfo(self):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		if lcdMode == 'off':
			return
		text1, text2, text3 = "", "", ""
		if self.currList == "filelist":
			text1 = _("filelist")
			text2 = self.filelist.getName()
		elif self.currList == "dblist":
			text1 = _("database")
			sel = self.dblist.getSelection()
			if sel is not None:
				text2 = sel.text.strip()
				if self.dblist.mode >= TITLELIST and not sel.nav:
					text2 = sel.text + sel.title.strip()
					text3 = sel.artist.strip()
		else:
			sel = self.playlist.getSelection()
			if sel is not None:
				text1 = self["songtitle"].getText()
				text2 = self["artist"].getText()
				text3 = self["album"].getText()
		if lcdMode == 'running':
			self.updateLCDText(text1 + ' - ' + text2 + ' - ' + text3, 1)
		elif lcdMode == 'oneline' or lcdMode == 'cover1':
			self.updateLCDText(text1 + ' ' + text2 + ' ' + text3, 1)
		else:
			self.updateLCDText(text1, 1)
			self.updateLCDText(text2, 2)
			self.updateLCDText(text3, 3)

# ---------------- Filelist actions
	def searchFilelist1(self):  # Search in pathname
		self.virtKeyboardActive = True
		self.session.openWithCallback(self.searchFilelistCallback1, VirtualKeyBoard, title=_("YAMP - Please enter query:"), text=self.lastTextSearch)

	def searchFilelist2(self):  # Search in filename
		self.virtKeyboardActive = True
		self.session.openWithCallback(self.searchFilelistCallback2, VirtualKeyBoard, title=_("YAMP - Please enter query:"), text=self.lastTextSearch)

	def searchFilelistCallback1(self, choice):
		if choice is not None:
			self.lastTextSearch = choice
			self.filelist.searchPath(choice)
			self.updateLCDInfo()
		self.virtKeyboardActive = False

	def searchFilelistCallback2(self, choice):
		if choice is not None:
			self.lastTextSearch = choice
			self.filelist.searchFile(choice)
			self.updateLCDInfo()
		self.virtKeyboardActive = False

# --------------- Database actions within YampScreen
# Only quick actions are executed in foreground
# Slow actions are executed in background and are interruptable, ideally without changes to the database
	def addFileToDb(self, filename=""):
		ref = eServiceReference(4097, 0, filename) if filename else self.filelist.getServiceRef()
		con, result = ConnectDatabase()
		if con and ref:
			try:
				dbInsert(con.cursor(), ref)
				con.commit()
			except DatabaseError as e:
				LOG(f"YampScreen: addFileToDb: {e}", "err")
			self.databaseChanged = True
		if con:
			con.close()
			self.updateDbMenuList()

	def changeDatabase(self, sql, values=(), clean=True):
		con, result = ConnectDatabase()
		if con:
			index = self.dblist.getSelectionIndex()
			try:
				con.execute(sql, values)
				if clean:
					removeUnusedEntries(con)
				con.commit()
			except DatabaseError as e:
				LOG(f"YampScreen: changeDatabase: {e}", "err")
			con.close()
			self.updateDbMenuList()
			self.dblist.moveToIndex(max(0, min(index, len(self.dblist) - 1)))

	def deletePlaylistEntry(self):
		sel = self.dblist.getSelection()
		if sel and not sel.nav:
			self.changeDatabase("DELETE FROM Playlists WHERE playlist_id = ?;", (sel.titleID,))

	def deleteSongEntry(self):
		sel = self.dblist.getSelection()
		if sel and not sel.nav:
			self.changeDatabase("DELETE FROM Titles WHERE title_id = ?;", (sel.titleID,))

	def deleteArtistMbid(self):
		sel = self.dblist.getSelection()
		if sel and not sel.nav:
			self.changeDatabase("UPDATE Artists SET mbid = NULL, picsLoadedDate = '2000-01-01' WHERE artist_id = ?;", (sel.artistID,), clean=False)

	def deleteArtistMbidAll(self):
		self.session.openWithCallback(self.deleteArtistMbidAllConfirmed, MessageBox, _("Do you really want to delete the musicbrainz-IDs for all artists from database?"), default=False)

	def deleteArtistMbidAllConfirmed(self, confirmed):
		if confirmed:
			self.changeDatabase("UPDATE Artists SET mbid = NULL, picsLoadedDate = '2000-01-01';", clean=False)

	def askDeleteTitles(self, name, idName, question):  # all titles of an artist, album, genre or year
		sel = self.dblist.getSelection()
		if sel and not sel.nav:
			self.session.openWithCallback(boundFunction(self.deleteTitlesConfirmed, idName, getattr(sel, idName)), MessageBox, question % getattr(sel, name), default=False)

	def deleteTitlesConfirmed(self, idName, value, confirmed):
		if confirmed:
			conditions = {"artistID": self.getSqlArtist(), "albumID": "album_id = :value", "genreID": "genre_id = :value", "dateID": "date_id = :value"}
			self.changeDatabase(f"DELETE FROM Titles WHERE {conditions[idName]};", {"value": value})

	def showSimilarSongs(self):
		sel = self.dblist.getSelection()
		if sel and not sel.nav:
			self.showSearchResult(SEARCHTITLELIST, sel.title, _("Search: %s") % sel.title)

	def searchDatabase(self, mode):
		self.virtKeyboardActive = True
		self.session.openWithCallback(boundFunction(self.searchDatabaseCallback, mode), VirtualKeyBoard, title=_("YAMP - Please enter query:"), text=self.lastDbSearch if mode == SEARCHTITLELIST else "")

	def searchDatabaseCallback(self, mode, choice):
		self.virtKeyboardActive = False
		if choice:
			if mode == SEARCHTITLELIST:
				self.lastDbSearch = choice
			self.showSearchResult(mode, choice, _("Search: %s") % choice)

	def showSearchResult(self, mode, text, menutitle):
		self.pushDblistStack(self.dblist.getSelectionIndex())
		self.buildDbMenuList(mode=mode, queryString=f"%{text}%", menutitle=menutitle)
		self.setLeftContentTitle()
		self.setColorButtons()

	def jumpToEntry(self):
		self.virtKeyboardActive = True
		self.session.openWithCallback(self.jumpToEntryCallback, VirtualKeyBoard, title=_("YAMP - Jump to letter(s):"), text="")

	def jumpToEntryCallback(self, choice):
		self.virtKeyboardActive = False
		if choice is not None and len(self.dblist) > 1:
			choice = choice.upper()
			entries = [x[0] for x in self.dblist.getDatabaseList()[1:]]  # without "[back]"
			names = [(x.title if self.dblist.mode >= TITLELIST else x.text).upper() for x in entries]
			self.dblist.moveToIndex(next((i for i, x in enumerate(names, 1) if x >= choice), len(names)))

	def compactDatabase(self):
		msg = _("Do you really want to compact the database?\nThis may take a while...")
		self.session.openWithCallback(self.compactDatabaseConfirmed, MessageBox, msg)

	def compactDatabaseConfirmed(self, confirmed):
		if confirmed:
			con, result = ConnectDatabase()
			if con:
				try:
					removeUnusedEntries(con)
					con.commit()
					con.execute("VACUUM")
				except DatabaseError as e:
					LOG(f"YampScreen: compactDatabaseConfirmed: {e}", "err")
				con.close()
				self.updateDbMenuList()

	def clearDatabaseFromMenu(self):
		self.session.openWithCallback(self.clearDatabaseConfirmed, MessageBox, _("Do you really want to clear the whole database?"), default=False)

	def clearDatabaseConfirmed(self, confirmed):
		if confirmed:
			clearDatabase()
			self.updateDbMenuList()

# -------------- Artist Art functions
	def getArtistPics(self, artist):
		if self.searchFanartConfig == 'off':
			return
		if not self.fanarttvPersonalApikey.strip():
			self.fanartDlTime = FANARTDLTIME
		else:
			self.fanartDlTime = FANARTDLTIMEPERSONAL
		LOG('YampScreen: getArtistPics: Start: artist: %s artistFanartDl: %s fanartdltime: %d' % (artist, self.artistFanartDl, self.fanartDlTime), 'all')

		if config.plugins.yampmusicplayer.capitalizeTitleAndArtist.value:
			artist = titlecase(artist)
		if self.artistFanartDl:
			return  # last download not yet finished
		if self.fanartDisplayTimer.isActive():
			self.fanartDisplayTimer.stop()
		self.artistFanartDl = artist
		self.getArtistMbid()  # Muscibrainz Artist id from database or online

	def getArtistPicsCB(self, artistId, mbid, picsLoadedDate='2000-01-01'):
		self.showFanartNumberDl()
		if mbid is None:
			mbid = ''
			self.artistFanartDl = ''
		LOG('YampScreen: getArtistPicsCB: artist: %s artistid: %d mbid: %s ' % (self.artistFanartDl, artistId, mbid), 'all')
		self.newArtistBg = False
		if self.searchFanartConfig == 'off':
			self.artistFanartDl = ''
			return
		try:
			if mbid:
				if self.searchFanartConfig == 'newArtists':
					if picsLoadedDate == '2000-01-01':
						configDays = 0  # is new Artist, search for pics
					else:
						configDays = 1000  # no new Artist, do notsearch for pics
				elif self.searchFanartConfig == 'always':
					configDays = 0  # search for pics
				else:
					configDays = int(self.searchFanartConfig)  # take period from config
				today = datetime.now().date()
				picsLoadedDate = datetime.strptime(picsLoadedDate, '%Y-%m-%d').date()
				if (today - picsLoadedDate).days < configDays:
					LOG('YampScreen: getArtistPicsCB: artist: %s: pics already loaded, finish' % (self.artistFanartDl), 'all')
					self.artistFanartDl = ''
					return
				artworkPath = config.plugins.yampmusicplayer.screenSaverArtworkPath.value
				self.pathArtistPic = self.getArtistArtDir(artworkPath, self.artistFanartDl)
				if not self.pathArtistPic:  # name without usable characters
					self.artistFanartDl = ''
					return
				LOG('YampScreen: getArtistPicsCB: pathArtistPic: %s' % (self.pathArtistPic), 'all')
				try:
					if not exists(self.pathArtistPic):
						makedirs(self.pathArtistPic)
					try:
						self.getFanarttv(mbid, artistId)
					except Exception as e:
						LOG('YampScreen: getArtistPicsCB: getFanarttv: EXCEPT: %s' % (str(e)), 'err')
						self.artistFanartDl = ''
				except Exception as e:
					LOG('YampScreen: getArtistPicsCB: could not create Artistartdir %s EXCEPT: %s' % (self.pathArtistPic, str(e)), 'err')
					self.artistFanartDl = ''
		except Exception as e:
			LOG('YampScreen: getArtistPicsCB: End: EXCEPT: %s' % (str(e)), 'err')
			self.artistFanartDl = ''

	def fanartDisplayStop(self):
		if self.fanartDisplayTimer.isActive():
			self.fanartDisplayTimer.stop()
		self.showFanartNumberDl()

	def showFanartNumberDl(self, text='', failed=False):
		try:
			if failed:
				self.fanartDisplayTimer.start(8000, True)
			if not text:
				lenList = len(self.artistBgPicsList)
				if lenList > 0:
					txt = _("Artist-Art-Pictures\ndownloading: ") + str(self.fanartNumberDl - lenList + 1) + ' / ' + str(self.fanartNumberDl)
				else:
					txt = ''
			else:
				txt = text
			if txt:
				self["musicbrainzlogo"].setBoolean(True)
				self["fanartlogo"].setBoolean(True)
				self["fanartdownload"].show()
				self["downloadBackground"].show()
			else:
				self["musicbrainzlogo"].setBoolean(False)
				self["fanartlogo"].setBoolean(False)
				self["fanartdownload"].hide()
				self["downloadBackground"].hide()
			self["fanartdownload"].setText(txt)
		except Exception as e:
			LOG('YampScreen: showFanartNumberDl: End: EXCEPT: %s' % (str(e)), 'err')

# get artist mbid form database or musicbrainz online
	def getArtistMbid(self):
		con, result = ConnectDatabase()
		row = None
		if con:
			try:
				row = con.execute("SELECT artist_id, mbid, picsLoadedDate FROM Artists WHERE artist = ?;", (self.artistFanartDl,)).fetchone()
			except DatabaseError as e:
				LOG(f"YampScreen: getArtistMbid: {e}", "err")
			con.close()
		if row is None:
			if con:
				msg = _("Artist %s not in database,\nonline search for artist-art at fanart.tv not possible") % (self.artistFanartDl)
				self.session.open(MessageBox, msg, type=MessageBox.TYPE_INFO, timeout=8)
			self.artistFanartDl = ''
		elif row[1] is None:
			self.getMbidOnline(row[0])
		else:
			self.getArtistPicsCB(*row)

	def getMbidOnline(self, artistId):
		try:
			txt = _('trying to get\nMusicbrainz-ID...')
			self.showFanartNumberDl(txt)
			searchArtist = self.artistFanartDl.replace('!', r'\!')
			searchArtist = searchArtist.replace('/', r'\/').strip()
			LOG('YampScreen: getMbidOnline: Artist: %s searchArtist: %s ' % (self.artistFanartDl, searchArtist), 'all')
			if config.plugins.yampmusicplayer.searchMbidMode.value == 'standard':
				url = "https://musicbrainz.org/ws/2/artist/?query=%s&dismax=true" % (quote(searchArtist))
			else:
				url = "https://musicbrainz.org/ws/2/artist/?query=%s" % (quote(searchArtist))
			LOG('YampScreen: getMbidOnline: url: %s' % (url), 'all')
			callback = boundFunction(self.getMbidParseXML, artistId)
			loadUrl(self, url, callback=callback, fail=self.getMbidFailed)
		except Exception as e:
			self.artistFanartDl = ''
			LOG('YampScreen: getMbidOnline: result musicbrainz search: EXCEPT: %s' % (str(e)), 'err')

	def getMbidParseXML(self, artistId, response):
		xmlstring = response.text
		artistlist = self.mbidParse(xmlstring)
		LOG('YampScreen: getMbidParseXML: artistlist: %s' % (artistlist), 'all')
		if len(artistlist) == 0:
			msg = _("Music-Brainz ID for Artist %s not found,\nonline search for artist-art at fanart.tv not possible") % (self.artistFanartDl)
			self.session.open(MessageBox, msg, type=MessageBox.TYPE_INFO, timeout=8)
			self.artistFanartDl = ''
			self.showFanartNumberDl(text=_('MbID\n not found'), failed=True)
		else:
			self.showArtistSelection(artistlist, artistId)  # maybe several artists found

	def mbidParse(self, xmlstring):
		minscore = 90 if self.currentIsVideo else config.plugins.yampmusicplayer.searchMbidMinScore.value
		artistlist = []
		try:
			for artist in xmlET.fromstring(xmlstring).iterfind(".//{*}artist"):
				score = next((int(value) for name, value in artist.items() if name.endswith("score")), 0)
				if score == 0 or score >= minscore:
					texts = [artist.findtext(f"{{*}}{x}", "") for x in ("name", "gender", "country", "disambiguation", "area/{*}name")]
					artistlist.append([texts[0], artist.get("type", ""), *texts[1:], artist.get("id", "")])
		except (xmlET.ParseError, ValueError) as e:
			LOG(f"YampScreen: mbidParse: {e}", "err")
		return artistlist

	def getMbidFailed(self, result):
		self.artistFanartDl = ''
		self.showFanartNumberDl(text=_('MbID\n download failed'), failed=True)

	def writeMbidToDb(self, mbid, artistId):
		if mbid:
			con, result = ConnectDatabase()
			if con:
				try:
					con.execute("UPDATE Artists SET mbid = ? WHERE artist_id = ?;", (mbid, artistId))
					con.commit()
				except DatabaseError as e:
					LOG(f"YampScreen: writeMbidToDb: {e}", "err")
				con.close()

	def getFanarttv(self, mbid, artistId):
		mbid = str(mbid)
		self.artistIdFanart = artistId
		url = "https://webservice.fanart.tv/v3/music/%s?api_key=%s" % (quote_plus(mbid), quote_plus(self.fanarttvAppApikey))
		if self.fanarttvPersonalApikey.strip():
			url = url + '&client_key=%s' % (quote_plus(self.fanarttvPersonalApikey))
		loadUrl(self, url, callback=self.getFanartParseJson, fail=self.getFanartFailed)
		self.showFanartNumberDl(text=_('trying to get\npicture list...'))

	def getFanartParseJson(self, response):
		try:
			urls = [x["url"] for x in response.json().get("artistbackground", [])]
		except (AttributeError, KeyError, ValueError) as e:
			LOG(f"YampScreen: getFanartParseJson: {e}", "err")
			self.getFanartFailed(e)
			return
		self.artistBgPicsList = [x for x in urls if basename(x) and not isfile(join(self.pathArtistPic, basename(x)))]
		LOG('YampScreen: getFanartParseJson: artist: %s pictures: %d new: %d' % (self.artistFanartDl, len(urls), len(self.artistBgPicsList)), 'all')
		if self.artistBgPicsList:
			self.fanartNumberDl = len(self.artistBgPicsList)
			self.fanartSuccessDl = 0
			self.downloadPiclist()
		else:  # do not search again
			self.writePicsloadedToDb()
			self.artistFanartDl = ''
			if urls:
				self.showFanartNumberDl()
			else:
				self.showFanartNumberDl(text=_('no pictures\nfound'), failed=True)

	def getFanartFailed(self, result):
		try:
			if str(result).startswith('404'):  # requests: "404 Client Error: Not Found for url: ..."
				self.showFanartNumberDl(text=_('fanart.tv\nno picture found'), failed=True)
				LOG('YampScreen: getFanartFailed: 404 not found', 'all')
				self.writePicsloadedToDb()
			else:
				self.showFanartNumberDl(text=_('picture list\ndownload failed'), failed=True)
				LOG('YampScreen: getFanartFailed: result: %s' % (str(result)), 'all')
		except Exception as e:
			LOG('YampScreen: getFanartFailed: EXCEPT: %s' % (str(e)), 'err')
		self.artistFanartDl = ''

	def downloadPiclist(self):
		LOG('YampScreen: downloadPiclist: Start: artist: %s len(artistBgPicsList): %d newArtistBg: %d' % (self.artistFanartDl, len(self.artistBgPicsList), self.newArtistBg), 'all')
		if self.fanartDlTime == FANARTDLTIME and (self.fanartNumberDl - len(self.artistBgPicsList)) == 5:
			LOG('YampScreen: downloadPiclist: limit personal api key', 'all')
			self.artistBgPicsList = []
		# download finished and artist is still the artist of download -> initScreensaver
		if len(self.artistBgPicsList) == 0:
			LOG('YampScreen: downloadPiclist: no (more) pictures', 'all')
			if self.fanartSuccessDl == self.fanartNumberDl:
				LOG('YampScreen: downloadPiclist: all successfully downloaded, writePicsloadedToDb: success: %d total: %d' % (self.fanartSuccessDl, self.fanartNumberDl), 'all')
				self.writePicsloadedToDb()
			if self.newArtistBg:
				currartist = self.currArtist
				if config.plugins.yampmusicplayer.capitalizeTitleAndArtist.value:
					currartist = titlecase(currartist)
				if currartist == self.artistFanartDl:
					self.slidePath = ""  # read the directory again
					self.initScreenSaver(artist=currartist)
					LOG('YampScreen: downloadPiclist: new artistbgpictures: initScreenSaver', 'all')
			self.artistFanartDl = ''
			self.showFanartNumberDl()
			return
		LOG('YampScreen: downloadPiclist: len(list) > 0: artistBgPicsList: %s' % (self.artistBgPicsList), 'all')
		url = self.artistBgPicsList[0]
		fullname = join(self.pathArtistPic, basename(url))
		self.showFanartNumberDl()
		try:
			LOG('YampScreen: downloadPiclist: fanartDlTimer start', 'all')
			self.fanartDlTimer.start(self.fanartDlTime, True)
			self.artistFanartDlFinished = False
			callback = boundFunction(self.artistartDownloadFinished, fullname)
			loadUrl(self, url, fullname, callback=callback, fail=self.artistartDownloadFailed)
		except Exception as e:
			LOG('YampScreen: downloadPiclist: getUrlData: EXCEPT: %s' % (str(e)), 'err')

	def fanartDlOk(self):  # from fanartDlTimer
		LOG('YampScreen: fanartDlOk: DlFinished: %d' % (self.artistFanartDlFinished), 'all')
		if not self.artistFanartDlFinished:
			return
		self.downloadPiclist()

	def artistartDownloadFinished(self, fullname, result):
		self.artistFanartDlFinished = True
		self.fanartSuccessDl += 1
		try:
			LOG('YampScreen: artistartDownloadFinished: success: %d fullname: %s artist: %s' % (self.fanartSuccessDl, fullname, self.artistFanartDl), 'all')
			if len(self.artistBgPicsList) > 0:
				self.artistBgPicsList.remove(self.artistBgPicsList[0])
			self.newArtistBg = True
		except Exception as e:
			LOG('YampScreen: artistartDownloadFinished: remove: EXCEPT: %s' % (str(e)), 'err')
		try:
			if not self.fanartDlTimer.isActive():
				self.downloadPiclist()
		except Exception as e:
			LOG('YampScreen: artistartDownloadFinished: downloadPiclist: EXCEPT: %s' % (str(e)), 'err')

	def artistartDownloadFailed(self, result):
		LOG("YampScreen: artistartDownloadFailed: DlTimerActive: %d artist: %s" % (self.fanartDlTimer.isActive(), self.artistFanartDl), 'all')
		self.artistFanartDlFinished = True
		if len(self.artistBgPicsList) > 0:
			try:
				actDownload = self.artistBgPicsList[0]
				self.artistBgPicsList.remove(actDownload)
			except Exception as e:
				LOG('YampScreen: artistartDownloadFailed: remove: EXCEPT: %s' % (str(e)), 'err')
		if not self.fanartDlTimer.isActive():
			self.downloadPiclist()

	def writePicsloadedToDb(self):
		con, result = ConnectDatabase()
		if con:
			try:
				con.execute("UPDATE Artists SET picsLoadedDate = ? WHERE artist_id = ?;", (datetime.now().date().isoformat(), self.artistIdFanart))
				con.commit()
			except DatabaseError as e:
				LOG(f"YampScreen: writePicsloadedToDb: {e}", "err")
			con.close()

	def showArtistSelection(self, artistlist, artistId):  # select artist, if several with same name
		if len(artistlist) > 1:
			self.hideScreenSaver()
			menu = [(", ".join(y for y in x[:6] if y), x[6]) for x in artistlist]
			title = _('Several Artists %s found at musicbrainz.org, please select Artist') % (self.artistFanartDl)
			width = max(len(title), max(len(x[0]) for x in menu) + 10)
			self.artistChoice = self.session.openWithCallback(boundFunction(self.showArtistSelectionCB, artistId), ChoiceBox, title=title.ljust(width) + '.', list=menu)
			self.artistChoiceTimer.start(30000, True)  # the music goes on, maybe nobody is there
		else:
			mbid = artistlist[0][6] if artistlist else None
			self.writeMbidToDb(mbid, artistId)
			self.getArtistPicsCB(artistId, mbid)

	def closeArtistChoice(self):
		if self.session.current_dialog is self.artistChoice:
			self.artistChoice.close(None)
		else:
			self.artistChoiceTimer.start(5000, True)  # another screen is open above it

	def showArtistSelectionCB(self, artistId, choice):
		self.artistChoiceTimer.stop()
		self.artistChoice = None
		mbid = choice[1] if choice else None
		self.writeMbidToDb(mbid, artistId)
		self.getArtistPicsCB(artistId, mbid)
		if not self.currentIsVideo or self.videoStartMode != "manual":
			self.resetScreenSaverTimer()


# Database actions own thread
# Possibly blocking database actions use their own thread and are called from their own screen (YampDatabaseScreen)
class YampDbActions:
	def __init__(self):
		self.messages = []  # append and pop(0) are thread safe
		self.messagePump = ePythonMessagePump()
		self.isRunning = False
		self.isCancelled = False

	def cancel(self):
		self.isCancelled = True

	def start(self, path, recursive):
		if not self.isRunning:
			self.isRunning = True
			self.isCancelled = False
			self.messages.clear()
			Thread(target=self.run, args=(path, recursive), daemon=True).start()

	def send(self, state, text1, text2):
		self.messages.append((state, text1, text2, self.counter[:]))
		self.messagePump.send(0)

	def run(self, path, recursive):
		self.counter = [0, 0, 0]  # added, updated, skipped
		text1 = _("Error!\nCan not open database!\nCheck if database path is correct and writeable!\n\nPress OK to close.")
		text2 = ""
		con, result = ConnectDatabase()
		if con:
			try:
				self.send(THREAD_WORKING, _("searching ... "), "")
				self.addDirToDatabase(con, path, recursive)
				text1 = _('Process aborted.') if self.isCancelled else _('Process finished.')
			except (DatabaseError, OSError) as e:
				LOG(f"YampDbActions: run: {e}", "err")
				text1 = _('Process aborted.') + f"\n\n{e}"
			con.close()
			text2 = _('%d files added to database\n\n') % self.counter[0] + _('%d files updated\n\n') % self.counter[1] + _('%d files skipped\n\n\n') % self.counter[2] + _('Press OK to close.')
		self.isRunning = False
		self.send(THREAD_FINISHED, text1, text2)

	def addDirToDatabase(self, con, path, recursive):
		value = int(config.plugins.yampmusicplayer.dbExcludeDir.value)
		excluded = dirExcludeOptions[:2] if value == 3 else dirExcludeOptions[value - 1:value] if value else []
		extensions = [x for x in MEDIA_EXTENSIONS if x not in (".dat", ".vob")]
		cursor = con.cursor()
		checkTime = time()
		for ref in YampFileList.findFiles(path, extensions, recursive, excluded, PLAYLISTSERVICES):
			if self.isCancelled:
				break
			result = dbInsert(cursor, ref)
			self.counter[{1: 0, 2: 1}.get(result, 2)] += 1
			if time() - checkTime >= 0.15:  # update interval for GUI
				con.commit()
				self.send(THREAD_WORKING, ref.getPath(), _("added to database (%d)\n\nupdated in database (%d)\n\nalready exists in database (%d)") % tuple(self.counter))
				checkTime = time()
		con.commit()


databaseActions = YampDbActions()


# More screens - Database Screen
class YampDatabaseScreenV33(YampLcdText, Screen):
	def __init__(self, session, path, recursive=False):
		Screen.__init__(self, session)
		self.skin = readSkin("YampDatabase.xml")
		self.finished = False
		self.runningUpdate = True
		self["title"] = Label(_("YAMP Music Player - Add directory incl. Subdirs to Database") if recursive else _("YAMP Music Player - Add directory to Database"))
		self["key_red"] = Label(_("Cancel"))
		self["key_green"] = Label("")
		self["message1"] = Label()
		self["message2"] = Label()
		self["actions"] = ActionMap(["YampActions", "YampOtherActions"],
		{
			"exit": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keyClose,
			"ok": self.keyClose,
		}, -1)
		self.onClose.append(self.__onClose)
		databaseActions.messagePump.recv_msg.get().append(self.gotThreadMsg)
		databaseActions.start(path, recursive)
		self.startupTimer = eTimer()
		self.startupTimer.callback.append(self.startupChecks)
		self.runningTimer = eTimer()
		self.runningTimer.callback.append(self.runningTimerCb)
		self.onLayoutFinish.append(self.layoutFinished)

	def keyCancel(self):
		if self.finished:
			self.close()
		else:
			databaseActions.cancel()

	def keyClose(self):
		if self.finished:
			self.close()

	def layoutFinished(self):
		self.startupTimer.start(1000, True)

	def startupChecks(self):
		if 'cover' in config.plugins.yampmusicplayer.yampLcdMode.value:
			self.summaries.showHideLcdCover(False)
		self.runningTimer.start(4000, False)

	def runningTimerCb(self):
		self.runningUpdate = True

	def gotThreadMsg(self, msg=None):
		if self.finished or not databaseActions.messages:
			return
		state, text1, text2, counter = databaseActions.messages.pop(0)
		self["message1"].setText(text1)
		self["message2"].setText(text2)
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		numbers = "%d-%d-%d" % tuple(counter)
		if lcdMode == 'running':
			if self.runningUpdate:
				self.updateLCDText(numbers, 1)
				self.runningUpdate = False
		elif lcdMode == 'oneline' or lcdMode == 'cover1':
			self.updateLCDText(_("DB Insert:") + numbers, 1)
		else:  # threelines or = cover3
			self.updateLCDText(str(counter[0]) + _(' inserted'), 1)
			self.updateLCDText(str(counter[1]) + _(' updated'), 2)
			self.updateLCDText(str(counter[2]) + _(' skipped'), 3)
		if state == THREAD_FINISHED:
			self.finished = True
			self.updateLCDText(_('DB insert finished'), 1)
			self["key_red"].setText('')
			self["key_green"].setText(_('OK'))

	def __onClose(self):
		databaseActions.messagePump.recv_msg.get().remove(self.gotThreadMsg)
		self.startupTimer.stop()
		self.runningTimer.stop()
		del self.startupTimer
		del self.runningTimer

# General routines - Database actions


def ConnectDatabase():
	dbPath = join(config.plugins.yampmusicplayer.databasePath.value, "yamp.db")
	try:
		con = connect(dbPath)
		if not access(dbPath, W_OK):
			LOG('ConnectDatabase: dbPath: no write access %s' % (dbPath), 'err')
			con.close()
			return None, 2
	except Exception as e:
		LOG('ConnectDatabase: cannot open database dbPath: %s : %s' % (dbPath, str(e)), 'err')
		return None, 1
	return con, 0


def clearDatabase():
	try:
		remove(join(config.plugins.yampmusicplayer.databasePath.value, "yamp.db"))
	except OSError as e:
		LOG(f"YampScreen: clearDatabase: {e}", "err")
	prepareDatabase()


def removeUnusedEntries(con):
	con.execute("DELETE FROM Artists WHERE artist_id NOT IN (SELECT artist_id FROM Titles UNION SELECT albumartist_id FROM Titles);")
	con.execute("DELETE FROM Albums WHERE album_id NOT IN (SELECT album_id FROM Titles);")
	con.execute("DELETE FROM Genres WHERE genre_id NOT IN (SELECT genre_id FROM Titles);")
	con.execute("DELETE FROM Dates WHERE date_id NOT IN (SELECT date_id FROM Titles);")


def prepareDatabase():  # create missing tables and upgrade the database of an old version
	albums = 0
	state = DB_ERROR
	con, result = ConnectDatabase()
	if con:
		con.isolation_level = None  # all or nothing, also for the changes of the tables
		try:
			con.execute("BEGIN")
			con.execute("CREATE TABLE IF NOT EXISTS Playlists (playlist_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, playlist_filename TEXT NOT NULL UNIQUE, playlist_title TEXT);")
			con.execute("CREATE TABLE IF NOT EXISTS Titles (title_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL UNIQUE, title TEXT, artist_id INTEGER, album_id INTEGER, genre_id INTEGER, date_id INTEGER, date TEXT, length TEXT, tracknr INTEGER, sref TEXT, albumartist_id INTEGER DEFAULT 0);")
			con.execute("CREATE TABLE IF NOT EXISTS Artists (artist_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, artist TEXT NOT NULL UNIQUE, mbid TEXT, picsLoadedDate TEXT DEFAULT '2000-01-01', artistShort TEXT);")
			con.execute("CREATE TABLE IF NOT EXISTS Albums (album_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, album TEXT NOT NULL);")
			con.execute("CREATE TABLE IF NOT EXISTS Genres (genre_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, genre TEXT NOT NULL UNIQUE);")
			con.execute("CREATE TABLE IF NOT EXISTS Dates (date_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL UNIQUE);")
			state = DB_OK if con.execute("SELECT COUNT (*) FROM Titles;").fetchone()[0] else DB_EMPTY
			artistColumns = [x[1] for x in con.execute("PRAGMA table_info(Artists);")]
			if "mbid" not in artistColumns:
				con.execute("ALTER TABLE Artists ADD COLUMN mbid TEXT;")
			if "artistShort" not in artistColumns:
				albums = upgradeDatabaseV331(con)
			titleColumns = [x[1] for x in con.execute("PRAGMA table_info(Titles);")]
			if "date_id" not in titleColumns:
				con.execute("ALTER TABLE Titles ADD COLUMN date_id INTEGER;")
			if "albumartist_id" not in titleColumns:
				con.execute("ALTER TABLE Titles ADD COLUMN albumartist_id INTEGER DEFAULT 0;")
				state = DB_UPGRADED if state == DB_OK else state
			con.execute("UPDATE Titles SET albumartist_id = artist_id WHERE albumartist_id = 0;")
			for table, column in (("Titles", "artist_id"), ("Titles", "albumartist_id"), ("Titles", "album_id"), ("Titles", "genre_id"), ("Titles", "date_id"), ("Artists", "artistShort"), ("Albums", "album")):
				con.execute(f"CREATE INDEX IF NOT EXISTS idx{table}_{column} ON {table} ({column});")
			con.execute("COMMIT")
		except DatabaseError as e:
			LOG(f"YampScreen: prepareDatabase: {e}", "err")
			state = DB_ERROR
			if con.in_transaction:
				con.execute("ROLLBACK")
		con.close()
	return albums, state


def upgradeDatabaseV331(con):  # new columns, the name of an album is no longer unique
	con.execute("ALTER TABLE Artists RENAME TO ArtistsOld;")
	con.execute("CREATE TABLE Artists (artist_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, artist TEXT NOT NULL UNIQUE, mbid TEXT, picsLoadedDate TEXT DEFAULT '2000-01-01', artistShort TEXT);")
	con.execute("INSERT INTO Artists (artist_id, artist, mbid) SELECT artist_id, artist, mbid FROM ArtistsOld;")
	con.execute("DROP TABLE ArtistsOld;")
	for artistId, artist in con.execute("SELECT artist_id, artist FROM Artists;").fetchall():
		con.execute("UPDATE Artists SET artistShort = ? WHERE artist_id = ?;", (removeFeaturing(artist), artistId))
	con.execute("ALTER TABLE Albums RENAME TO AlbumsOld;")
	con.execute("CREATE TABLE Albums (album_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, album TEXT NOT NULL);")
	con.execute("INSERT INTO Albums (album_id, album) SELECT album_id, album FROM AlbumsOld;")
	con.execute("DROP TABLE AlbumsOld;")
	# "Greatest Hits" was one album for all artists
	titles = con.execute("SELECT title_id, artist_id, Titles.album_id FROM Titles INNER JOIN Albums ON Titles.album_id = Albums.album_id WHERE Albums.album LIKE 'GREATEST HITS';").fetchall()
	newAlbums = {}
	for titleId, artistId, albumId in titles:
		if (artistId, albumId) not in newAlbums:
			newAlbums[(artistId, albumId)] = con.execute("INSERT INTO Albums (album) VALUES('Greatest Hits');").lastrowid
		con.execute("UPDATE Titles SET album_id = ? WHERE title_id = ?;", (newAlbums[(artistId, albumId)], titleId))
	con.execute("DELETE FROM Albums WHERE album LIKE 'GREATEST HITS' AND album_id NOT IN (SELECT album_id FROM Titles);")
	return len(titles)


def removeFeaturing(artist):
	return sub('(?i)( +feat)(.*)', '', artist).strip()


def getEntryId(cursor, table, column, value, **others):  # look for the entry, create it if it is missing
	idName = f"{column}_id"
	row = cursor.execute(f"SELECT {idName} FROM {table} WHERE {column} = ?;", (value,)).fetchone()
	if row is None:
		names = [column, *others]
		cursor.execute(f"INSERT INTO {table} ({', '.join(names)}) VALUES({', '.join('?' * len(names))});", (value, *others.values()))
		return cursor.lastrowid
	return row[0]


def dbInsert(cursor, ref):  # Return: 0: skipped, 1: added 2: updated
	filename = ref.getPath()
	if filename.lower().endswith(PLAYLIST_EXTENSIONS):
		cursor.execute("INSERT OR IGNORE INTO Playlists (playlist_filename, playlist_title) VALUES(?, ?);", (filename, ref.getName() or basename(filename)))
		return 1 if cursor.rowcount == 1 else 0
	title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = readID3Infos(filename)
	if config.plugins.yampmusicplayer.capitalizeTitleAndArtist.value:
		title = titlecase(title)
		artist = titlecase(artist)
		albumartist = titlecase(albumartist)
	albumartist = albumartist or artist
	artistId = getEntryId(cursor, "Artists", "artist", artist, artistShort=removeFeaturing(artist))
	albumartistId = getEntryId(cursor, "Artists", "artist", albumartist, artistShort=removeFeaturing(albumartist))
	if album.lower().startswith("greatest hits"):  # one album for each artist
		row = cursor.execute("SELECT Titles.album_id FROM Titles INNER JOIN Albums ON Titles.album_id = Albums.album_id WHERE Titles.artist_id = ? AND Albums.album = ? COLLATE NOCASE;", (artistId, album)).fetchone()
		albumId = row[0] if row else cursor.execute("INSERT INTO Albums (album) VALUES(?);", (album,)).lastrowid
	else:
		albumId = getEntryId(cursor, "Albums", "album", album)
	genreId = getEntryId(cursor, "Genres", "genre", genre)
	dateId = getEntryId(cursor, "Dates", "date", date[:4] if date[:4].isdigit() else "n/a")
	values = (title, artistId, albumId, genreId, dateId, length, date, tracknr, albumartistId)
	row = cursor.execute("SELECT title, artist_id, album_id, genre_id, date_id, length, date, tracknr, albumartist_id FROM Titles WHERE filename = ?;", (filename,)).fetchone()
	if row is None:
		cursor.execute("INSERT INTO Titles (title, artist_id, album_id, genre_id, date_id, length, date, tracknr, albumartist_id, filename, sref) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);", (*values, filename, str(ServiceReference(ref))))
		return 1
	if row != values:
		cursor.execute("UPDATE Titles SET title = ?, artist_id = ?, album_id = ?, genre_id = ?, date_id = ?, length = ?, date = ?, tracknr = ?, albumartist_id = ? WHERE filename = ?;", (*values, filename))
		return 2
	return 0


#######################################################################
# titlecase()
#
# Original Perl version by: John Gruber http://daringfireball.net/ 10 May 2008
# Python version by Stuart Colville http://muffinresearch.co.uk
# License: http://www.opensource.org/licenses/mit-license.php
# Adapted by AlfredENeumann, Jan. 2016, Jan 2023, Feb. 2024
#
#######################################################################

SMALL = r'a|an|and|as|at|but|by|en|for|if|in|of|on|or|the|to|v\.?|via|vs|der|die|das|dem|des|ein|eine|ist|mit|und|von\.?'
PUNCT = r"""!"#$%&'‘()*+,\-./:;?@[\\\]_`{|}~"""
SMALL_WORDS = compile(r'^(%s)$' % SMALL, I)
INLINE_PERIOD = compile(r'[a-z][.][a-z]', I)
UC_ELSEWHERE = compile(r'[%s]*?[a-zA-Z]+[A-Z]+?' % PUNCT)
CAPFIRST = compile(r"^[%s]*?([A-Za-z])" % PUNCT)
SMALL_FIRST = compile(r'^([%s]*)(%s)\b' % (PUNCT, SMALL), I)
SMALL_LAST = compile(r'\b(%s)[%s]?$' % (SMALL, PUNCT), I)
SUBPHRASE = compile(r'([:.;?!][ ])(%s)' % SMALL)
APOS_SECOND = compile(r"^[dol]{1}['‘]{1}[a-z]+$", I)
ALL_CAPS = compile(r'^[A-Z\s\d%s]+$' % PUNCT)
UC_INITIALS = compile(r"^(?:[A-Z]{1}\.{1}|[A-Z]{1}\.{1}[A-Z]{1})+$")
MAC_MC = compile(r"^([Mm]c)(\w.+)")


def titlecase(text):
	"""
	Titlecases input text
	This filter changes all words to Title Caps, and attempts to be clever
	about *un*capitalizing SMALL words like a/an/the in the input.
	The list of "SMALL words" which are not capped comes from
	the New York Times Manual of Style, plus 'vs' and 'v'.

	AlfredENeumann: in <yampDir> No Titlecase, txt excludes may be defined
	"""
	for excl in yampTitlecaseNochange:
		if text.startswith(excl):
			return (text)

	lines = split('[\r\n]+', text)
	processed = []
	for line in lines:
		all_caps = ALL_CAPS.match(line)
		words = split('[\t ]', line)
		tc_line = []
		for word in words:
			if all_caps and UC_INITIALS.match(word):
				tc_line.append(word)
				continue
			if APOS_SECOND.match(word):
				if len(word[0]) == 1 and word[0] not in 'aeiouAEIOU':
					word = word[0].lower() + word[1] + word[2].upper() + word[3:]
				else:
					word = word[0].upper() + word[1] + word[2].upper() + word[3:]
				tc_line.append(word)
				continue
			if INLINE_PERIOD.search(word) or (not all_caps and UC_ELSEWHERE.match(word)):
				tc_line.append(word)
				continue
			if SMALL_WORDS.match(word):
				tc_line.append(word.lower())
				continue
			match = MAC_MC.match(word)
			if match:
				tc_line.append("%s%s" % (match.group(1).capitalize(), match.group(2).capitalize()))
				continue
			if "/" in word and "//" not in word:
				tc_line.append("/".join(titlecase(x) for x in word.split('/')))
				continue
			if '-' in word:
				tc_line.append("-".join(titlecase(x) for x in word.split('-')))
				continue
			if all_caps:
				word = word.lower()
			# Just a normal word that needs to be capitalized
			tc_line.append(CAPFIRST.sub(lambda m: m.group(0).upper(), word))
		result = " ".join(tc_line)
		result = SMALL_FIRST.sub(lambda m: '%s%s' % (m.group(1), m.group(2).capitalize()), result)
		result = SMALL_LAST.sub(lambda m: m.group(0).capitalize(), result)
		result = SUBPHRASE.sub(lambda m: '%s%s' % (m.group(1), m.group(2).capitalize()), result)
		processed.append(result)
	return "\n".join(processed)
