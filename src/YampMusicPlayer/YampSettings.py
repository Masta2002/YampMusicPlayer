#######################################################################
#
#    YAMP - Yet Another Music Player - Settings
#    Version 3.3.2 2024-02-28
#    Coded by AlfredENeumann (c)2016-2023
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

from os.path import exists, join

from enigma import getDesktop

from Components.config import config, ConfigDirectory, ConfigInteger, ConfigSelection, ConfigText, ConfigYesNo

from . import _
from .YampGlobals import yampDir

# plugin.py creates config.plugins.yampmusicplayer and the two settings it needs when Enigma2 starts.
# Everything else is only created when YAMP is opened for the first time.

dirExcludeOptions = []
textfile = join(yampDir, 'ExcludeSubDirs.txt')
if exists(textfile):
	with open(textfile, encoding="utf-8", errors="replace") as f:
		dirExcludeOptions = [x.strip() for x in f if x.strip() and not x.startswith(";")]

colors = [
	("#FFFFFF", _("white")),
	("#FF0000", _("red")),
	("#00FF00", _("green")),
	("#0000FF", _("blue")),
	("#FFFF00", _("yellow")),
	("#A4C400", _("lime green")),
	("#BDFF2F", _("light green")),
	("#FF69B4", _("pink")),
	("#FF00FF", _("magenta")),
	("#A81CEE", _("violett")),
	("#1BA1E2", _("cyan")),
	("#33B5E5", _("light blue")),
	("#FFB347", _("orange")),
	]

skinTexts = [_("Standard skin HD"), _("Standard skin HD with Video Preview"), _("Custom skin HD"), ("Full HD standard skin"), ("Full HD coffee skin"), _("Full HD standard skin (special VTi)"), _("Custom Full HD skin")]

# Miscellaneous
config.plugins.yampmusicplayer.debugPath = ConfigDirectory(default="/home/root/logs")
config.plugins.yampmusicplayer.yampDebugMode = ConfigSelection(default="error", choices=[
			("off", _("off")),
			("error", _("errors only")),
			("all", _("all")),
			("special", _("special")),
			("special2", _("special2")),
			("special3", _("special3")),
			("special4", _("special4")),
			])

# General Adjustments
if getDesktop(0).size().width() > 1280:
	config.plugins.yampmusicplayer.yampSkin = ConfigSelection(default="fhd", choices=[
		("default", _("Standard skin (HD)")),
		("defaultTV", _("Standard skin (HD) with Video Preview")),
		("custom", _("Custom skin (HD)")),
		("fhd", _("Full HD standard skin")),
		("fhdCoffee", _("Full HD 'coffee' skin")),
		("fhdCustom", _("Custom Full HD skin")),
		])
else:  # HD
	config.plugins.yampmusicplayer.yampSkin = ConfigSelection(default="default", choices=[
		("default", _("Standard skin (HD)")),
		("defaultTV", _("Standard skin (HD) with Video Preview")),
		("fhdCoffee", _("Full HD 'coffee' skin")),
		("custom", _("Custom skin (HD)")),
		])

config.plugins.yampmusicplayer.databasePath = ConfigDirectory(default="/media/hdd/Yamp/")
config.plugins.yampmusicplayer.musicFilePath = ConfigDirectory(default="/media/hdd/")
config.plugins.yampmusicplayer.saveLastFilebrowserPath = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.playlistPath = ConfigDirectory(default="/media/hdd/Yamp/Playlists/")
config.plugins.yampmusicplayer.useSingleLyricsPath = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.lyricsPath = ConfigDirectory(default="/media/hdd/Yamp/Lyrics/")
config.plugins.yampmusicplayer.screenSaverSlidePath = ConfigDirectory(default="/media/hdd/")
config.plugins.yampmusicplayer.screenSaverArtworkPath = ConfigDirectory(default="/media/hdd/Yamp/ArtistPics/")

# Databaselist / Playlist
config.plugins.yampmusicplayer.fileListTitleLayout = ConfigSelection(default="titleAndPath", choices=[
		("titleOnly", _("Title Only")),
		("pathOnly", _("Path Only")),
		("titleAndPath", _("Title and Path")),
		])
excludeChoices = [("0", _("no exclude"))]
if dirExcludeOptions:
	excludeChoices.append(("1", dirExcludeOptions[0]))
if len(dirExcludeOptions) > 1:
	excludeChoices.append(("2", dirExcludeOptions[1]))
	excludeChoices.append(("3", _('%s or %s') % (dirExcludeOptions[0], dirExcludeOptions[1])))
config.plugins.yampmusicplayer.dbExcludeDir = ConfigSelection(default=excludeChoices[-1][0], choices=excludeChoices)
config.plugins.yampmusicplayer.dbArtistReduce = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.titleOnlyOnceInSelection = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.capitalizeTitleAndArtist = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.playlistLayout = ConfigSelection(default="titart", choices=[
		("fn", _("Filename without Extension")),
		("fnext", _("Filename with Extension")),
		("tit", _("Title")),
		("titart", _("Title and Artist")),
		("titart2", _("Artist and Title")),
		])
config.plugins.yampmusicplayer.displayNext = ConfigSelection(default="0", choices=[
		("0", _("Title - Artist - Album")),
		("1", _("Title - Album - Artist")),
		("2", _("Artist - Title - Album")),
		("3", _("Artist - Album - Title")),
		("4", _("Title - Artist")),
		("5", _("Title - Album")),
		("6", _("Artist - Title")),
		("7", _("Artist - Album")),
		("8", _("Title")),
		])
config.plugins.yampmusicplayer.displayUnknown = ConfigSelection(default="0", choices=[
		("0", _("no change: <n/a>")),
		("1", _("3 x blank: <   >")),
		("2", _("blank - minus - blank: < - >")),
		("3", _("blank - dot - blank: < . >")),
		])
config.plugins.yampmusicplayer.savePlaylistOnExit = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.repeatPlaylistAtEnd = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.wrapMovePlaylist = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.startImmediate = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.gapCorrection = ConfigInteger(0, limits=(0, 100))

# Cover Search
coverSearchChoices = [
		("0", _("off")),
		("coverID3", _("search in ID3-tags (mp3, flac, m4a, mp4)")),
		("coverDirTitle", _("search for <title>.<ext> in title-directory")),
		("coverAlbum", _("search for albumcover.<ext> in title-directory")),
		("coverDirAny", _("search for any picture in title-directory")),
		("coverGoogle", _("search at google online")),
		]
config.plugins.yampmusicplayer.prioCover1 = ConfigSelection(default="coverID3", choices=coverSearchChoices)
config.plugins.yampmusicplayer.prioCover2 = ConfigSelection(default="coverDirTitle", choices=coverSearchChoices)
config.plugins.yampmusicplayer.prioCover3 = ConfigSelection(default="coverAlbum", choices=coverSearchChoices)
config.plugins.yampmusicplayer.prioCover4 = ConfigSelection(default="0", choices=coverSearchChoices)
config.plugins.yampmusicplayer.prioCover5 = ConfigSelection(default="coverGoogle", choices=coverSearchChoices)
config.plugins.yampmusicplayer.searchGoogleCoverVideo = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.saveCover = ConfigSelection(default="0", choices=[
		("0", _("off")),
		("titleNoPicture", _("save <title>.<ext> if no picture in song dir")),
		("titleNoTitle", _("save <title>.<ext> if not existing in song dir")),
		("titleAlways", _("save <title>.<ext>, overwrite existing")),
		("albumNoAlbum", _("save albumcover.<ext> if not existing")),
		("albumAlways", _("save albumcover.<ext>, overwrite existing")),
		])

# Lyrics Search
lyrSearchChoices = [
		("0", _("off")),
		("lyricsFile", _("search in lyrics-directory")),
		("lyricsID3", _("search in ID3-tags (mp3, flac, m4a, mp4)")),
		("lyricsAZ", _("search at azlyrics.com online")),
		("lyricsChart", _("search at chartlyrics.com online")),
		]
config.plugins.yampmusicplayer.prioLyrics1 = ConfigSelection(default="lyricsFile", choices=lyrSearchChoices)
config.plugins.yampmusicplayer.prioLyrics2 = ConfigSelection(default="lyricsID3", choices=lyrSearchChoices)
config.plugins.yampmusicplayer.prioLyrics3 = ConfigSelection(default="lyricsAZ", choices=lyrSearchChoices)
config.plugins.yampmusicplayer.prioLyrics4 = ConfigSelection(default="lyricsChart", choices=lyrSearchChoices)
config.plugins.yampmusicplayer.autoSaveLyrics = ConfigYesNo(default=False)

# Fanart Search
config.plugins.yampmusicplayer.searchFanart = ConfigSelection(default="60", choices=[
		("off", _("off")),
		("newArtists", _("search only for new artists")),
		("15", _("search every 15 days")),
		("30", _("search every 30 days")),
		("60", _("search every 60 days")),
		("90", _("search every 90 days")),
		("180", _("search every 180 days")),
		("always", _("search always")),
		])
config.plugins.yampmusicplayer.fanarttvPersonal = ConfigText(default='1234567890abcdef7890123456789012', fixed_size=True, visible_width=33)  # personal api key
config.plugins.yampmusicplayer.fanarttvPersonal.setUseableChars('0123456789abcdef')
config.plugins.yampmusicplayer.searchMbidMode = ConfigSelection(default="standard", choices=[
		("standard", _("standard like on muscicbrainz website")),
		("special", _("special, use if standard is not working")),
		])
config.plugins.yampmusicplayer.searchMbidMinScore = ConfigInteger(95, limits=(1, 100))

# Screensaver
config.plugins.yampmusicplayer.screenSaverMode = ConfigSelection(default="artwork", choices=[
		("blank", _("Blank screen")),
		("standard", _("Standard Screensaver")),
		("custom", _("Custom Screensaver (Dia-Show)")),
		("artwork", _("Artwork as Screensaver")),
		])
config.plugins.yampmusicplayer.screenSaverBg = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.resetScreenSaverBg = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.screenSaverSubDirs = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.screenSaverWait = ConfigInteger(10, limits=(0, 600))
config.plugins.yampmusicplayer.screenSaverNextSlide = ConfigInteger(10, limits=(5, 99))
config.plugins.yampmusicplayer.screenSaverSort = ConfigSelection(default="shuffle", choices=[
		("nosort", _("not sorting")),
		("sortA", _("sorting A->Z")),
		("sortZ", _("sorting Z->A")),
		("shuffle", _("shuffling")),
		])
config.plugins.yampmusicplayer.screenSaverLeft = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.manKeyScreensaver = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.maxTimeSSoffMan = ConfigInteger(600, limits=(0, 1200))
config.plugins.yampmusicplayer.showInfoBarBg = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.showClockSS = ConfigSelection(default="no", choices=[
		("no", _("no")),
		("clock", _("clock only")),
		("clockbg", _("clock with background")),
		("date", _("date only")),
		("datebg", _("date with background")),
		("clockdate", _("clock and date")),
		("clockdatebg", _("clock and date with background")),
		])

# Operation / Display
config.plugins.yampmusicplayer.playlistMoveMulti = ConfigInteger(10, limits=(2, 50))
config.plugins.yampmusicplayer.coverScrollTime = ConfigInteger(10, limits=(0, 600))
config.plugins.yampmusicplayer.fileListIcons = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.playListIcons = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.displaySkinname = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.displayButtonHelp = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.displayDiaName = ConfigSelection(default="no", choices=[
		("no", _("no")),
		("name", _("filename only")),
		("namebg", _("filename with background")),
		("pathname", _("path + filename")),
		("pathnamebg", _("path + filename with background")),
		])
config.plugins.yampmusicplayer.showPlayListLen = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.newExitKey = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.commonPlayPause = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.commonTvRadio = ConfigSelection(default="no", choices=[
		("no", _("no")),
		("TvShuffle", _("Tv shuffle, TvLong PL endless")),
		("TvEndless", _("Tv PL endless, TvLong shuffle")),
		("RadioShuffle", _("Radio shuffle, RadioLong PL endless")),
		("RadioEndless", _("Radio PL endless, RadioLong shuffle")),
		])
config.plugins.yampmusicplayer.showHelpStart = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.yampConfirmExit = ConfigYesNo(default=True)

if config.plugins.yampmusicplayer.yampSkin.value == 'default' or config.plugins.yampmusicplayer.yampSkin.value == 'defaultDreamOS':
	config.plugins.yampmusicplayer.yampShowTV = ConfigSelection(default="no", choices=[
		("no", _("no TV at all")),
		("AudioStart", _("Audio only on Start only")),
		("Audio", _("Audio always")),
		])
else:
	config.plugins.yampmusicplayer.yampShowTV = ConfigSelection(default="no", choices=[
		("no", _("no TV at all")),
		("AudioStart", _("Audio only on Start only")),
		("AudioPicStart", _("With picture on Start only")),
		("Audio", _("Audio always")),
		("AudioPic", _("With picture always")),
		])

# Lyrics
config.plugins.yampmusicplayer.lyricsMinLinesScroll = ConfigInteger(20, limits=(0, 100))
config.plugins.yampmusicplayer.lyricsScrollLine = ConfigInteger(7, limits=(1, 100))
config.plugins.yampmusicplayer.lyricsOffsetTime = ConfigInteger(1000, limits=(0, 5000))
config.plugins.yampmusicplayer.lyricsPlayOffsetTime = ConfigInteger(0, limits=(-10000, 10000))
config.plugins.yampmusicplayer.karaokeMaxTime = ConfigInteger(10, limits=(0, 600))
config.plugins.yampmusicplayer.karaokeBg = ConfigSelection(default="both", choices=[
		("no", _("no")),
		("small", _("only small karaoke line (key Text)")),
		("big", _("only big karaoke line (key Text long)")),
		("both", _("small and big karaoke line")),
		])

# Video
config.plugins.yampmusicplayer.videoAutoFull = ConfigSelection(default="screensaver", choices=[
		("immediate", _("immediate")),
		("screensaver", _("screensaver delay")),
		("manual", _("only manual (key ok)")),
		])
config.plugins.yampmusicplayer.showTimeVideoTitle = ConfigInteger(10, limits=(0, 10000))
config.plugins.yampmusicplayer.showClockVideo = ConfigSelection(default="no", choices=[
		("no", _("no")),
		("clock", _("clock only")),
		("clockbg", _("clock with background")),
		("date", _("date only")),
		("datebg", _("date with background")),
		("clockdate", _("clock and date")),
		("clockdatebg", _("clock and date with background")),
		])
config.plugins.yampmusicplayer.showLyricsOnVideo = ConfigYesNo(default=True)
config.plugins.yampmusicplayer.insertBlankVideo = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.blankVideoDelay = ConfigInteger(250, limits=(0, 6000))

# Box Display
try:
	config.plugins.yampmusicplayer.yampLcdMode = ConfigSelection(default="threelines", choices=[
			("off", _("off - useful for LCD4linux or similar")),
			("oneline", _("1 line display")),
			("threelines", _("3 lines display")),
			("cover", _("display cover (graphical)")),
			("cover1", _("display cover (graphical) + 1 line text")),
			("cover3", _("display cover (graphical) + 3 lines text")),
			("running", _("Running Text (graphical)")),
			])
	config.plugins.yampmusicplayer.lcdSize = ConfigSelection(default="custom", choices=[
			("800x480", _("800 x 480")),
			("480x320", _("480 x 320")),
			("400x240", _("400 x 240")),
			("320x200", _("320 x 240")),
			("220x176", _("220 x 176")),
			("132x64", _("132 x 64")),
			("custom", _("custom")),
			])
	config.plugins.yampmusicplayer.lcdFontSize = ConfigInteger(32, limits=(10, 200))
	config.plugins.yampmusicplayer.lcdTextLen = ConfigInteger(160, limits=(10, 999))
	config.plugins.yampmusicplayer.lcdTextHoriz = ConfigSelection(default="left", choices=[
			("left", _("left")),
			("center", _("center")),
			("right", _("right")),
			])

	config.plugins.yampmusicplayer.lcdColorLine1 = ConfigSelection(default="#FFFFFF", choices=colors)
	config.plugins.yampmusicplayer.lcdColorLine2 = ConfigSelection(default="#FFFFFF", choices=colors)
	config.plugins.yampmusicplayer.lcdColorLine3 = ConfigSelection(default="#FFFFFF", choices=colors)

	config.plugins.yampmusicplayer.lcdCoverSize = ConfigInteger(60, limits=(10, 999))
	config.plugins.yampmusicplayer.lcdCoverColor = ConfigSelection(default="bw", choices=[
			("bw", _("black & white")),
			("bwt", _("black & white transparent")),
			("color", _("color")),
			("colort", _("color transparent")),
			])
	config.plugins.yampmusicplayer.lcdCoverHoriz = ConfigSelection(default="right", choices=[
			("left", _("left")),
			("center", _("center")),
			("right", _("right")),
			])
	config.plugins.yampmusicplayer.lcdCoverVert = ConfigSelection(default="center", choices=[
			("top", _("top")),
			("center", _("center")),
			("bottom", _("bottom")),
			])
except Exception:
	pass
config.plugins.yampmusicplayer.lcdRunningFontSize = ConfigInteger(38, limits=(1, 500))

# Miscellaneous
config.plugins.yampmusicplayer.yampDebugMemory = ConfigYesNo(default=False)

# config entries not configurable by user
config.plugins.yampmusicplayer.lastVersionDate = ConfigInteger(0)
config.plugins.yampmusicplayer.startWithDatabase = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.shuffle = ConfigYesNo(default=False)
config.plugins.yampmusicplayer.lastPlaylistIndex = ConfigInteger(-1)
config.plugins.yampmusicplayer.lastSlide = ConfigText(default="")
config.plugins.yampmusicplayer.debugFile = ConfigText(default="")
config.plugins.yampmusicplayer.lcdTextPosX = ConfigInteger(0)
config.plugins.yampmusicplayer.lcdTextLeftMin = ConfigInteger(0)
config.plugins.yampmusicplayer.lcdTextTopMin = ConfigInteger(0)
config.plugins.yampmusicplayer.lcdCoverPosX = ConfigInteger(0)
config.plugins.yampmusicplayer.lcdCoverPosY = ConfigInteger(0)
config.plugins.yampmusicplayer.karaokeFileOffsetVal = ConfigInteger(0)
config.plugins.yampmusicplayer.separator = ConfigSelection(default="1", choices=[('1', '')])
