#######################################################################
#
# YAMP - Yet Another Music Player - DatabaseList
# Version 3.3.2 2024-03-10
# Coded by JohnHenry (c)2013 (up to V2.6.5)
# Extended by AlfredENeumann (c)2016-2024
# Last change: 2025-09-26 by Mr.Servo @OpenATV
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

from enigma import eListboxPythonMultiContent, eListbox, fontRenderClass, RT_VALIGN_TOP, RT_VALIGN_CENTER, RT_VALIGN_BOTTOM, RT_HALIGN_LEFT, RT_HALIGN_RIGHT, RT_HALIGN_CENTER
from Components.GUIComponent import GUIComponent
from Components.MultiContent import MultiContentEntryText
from skin import parseFont, parseColor
from .YampSkin import YampListSkin
from .myLogger import LOG


class YampDatabaseList(GUIComponent):
	def __init__(self, enableWrapAround=True):
		GUIComponent.__init__(self)
		try:  # !!!evtl. noch andere Vorgaben fuer FHD
			self.itemFont0 = parseFont("Regular;18", ((1, 1), (1, 1)))
			self.itemFont1 = parseFont("Regular;16", ((1, 1), (1, 1)))
			self.myItemHeight = 23
		except Exception:
			LOG('YampDatabaseList: init: setDefaults:  EXCEPT', 'err')
		self.list = []
		self.mode = 0
		self.lines = 1
		self.title = ""
		self.onSelectionChanged = []
		self.enableWrapAround = enableWrapAround
		self.l = eListboxPythonMultiContent()
		try:
			self.l.setBuildFunc(self.buildEntry)
		except Exception as e:
			LOG('YampDatabaseList:__init__:setBuildFunc: EXCEPT: ' + str(e), 'err')

	GUI_WIDGET = eListbox
	DEFAULTS = {
		"itemSizeLine1": "", "itemHeightLine2": "", "itemPosLine1": "", "itemPosLine2": "",
		"itemWidthLine1R": "80", "itemWidthLine2R": "150", "itemVAlignLine1": "top", "itemVAlignLine2": "top",
		"itemColorLine1": "", "itemColorSelLine1": "", "itemColorLine2": "#777777", "itemColorSelLine2": "#AAAAAA",
	}

	def buildEntry(self, item):
		res = [None]
		if not self.parItemSizeLine1exist:
			self.line1sizeX = self.l.getItemSize().width()
			self.posXline1Right = self.line1sizeX - self.widthLine1Right
			self.posXline2Right = self.line1sizeX - self.widthLine2Right
		align1 = RT_HALIGN_CENTER | self.alignVertLine1 if item.nav else RT_HALIGN_LEFT | self.alignVertLine1
		if self.lines == 1:
			if self.parItemCol1exist and self.parItemColSel1exist:
				res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX, self.line1sizeY), font=0, color=self.colorLine1, color_sel=self.colorSelLine1, flags=align1, text="%s" % item.text))
			else:
				res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX, self.line1sizeY), font=0, flags=align1, text="%s" % item.text))
		else:  # 2 lines
			if self.parItemCol1exist and self.parItemColSel1exist:
				# line 1 with color
				if item.nav:
					res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX, self.line1sizeY), font=0, color=self.colorLine1, color_sel=self.colorSelLine1, flags=align1, text="%s" % item.text))
				else:
					res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX - self.line1PosX - self.widthLine1Right, self.line1sizeY), font=0, color=self.colorLine1, color_sel=self.colorSelLine1, flags=align1, text="%s%s  -  %s" % (item.text, item.title, item.artist)))
					# length, 1st line right
					res.append(MultiContentEntryText(pos=(self.posXline1Right, self.line1PosY), size=(self.widthLine1Right, self.line1sizeY), font=0, color=self.colorLine1, color_sel=self.colorSelLine1, flags=RT_HALIGN_RIGHT | self.alignVertLine1, text="%s" % item.length))
			else:  # line 1 no color
				if item.nav:
					res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX, self.line1sizeY), font=0, flags=align1, text="%s" % item.text))
				else:
					res.append(MultiContentEntryText(pos=(self.line1PosX, self.line1PosY), size=(self.line1sizeX - self.line1PosX - self.widthLine1Right, self.line1sizeY), font=0, flags=align1, text="%s%s  -  %s" % (item.text, item.title, item.artist)))
					# length, 1st line right
					res.append(MultiContentEntryText(pos=(self.posXline1Right, self.line1PosY), size=(self.widthLine1Right, self.line1sizeY), font=0, flags=RT_HALIGN_RIGHT | self.alignVertLine1, text="%s" % item.length))
			if not item.nav:  # line 2
				res.append(MultiContentEntryText(pos=(self.line2PosX, self.line2PosY), size=(self.line1sizeX - self.line2PosX - self.widthLine2Right, self.line2sizeY), font=1, color=self.colorLine2, color_sel=self.colorSelLine2, flags=RT_HALIGN_LEFT | self.alignVertLine2, text="%s  (%s)" % (item.album, item.date)))
				# genre, line 2 right
				res.append(MultiContentEntryText(pos=(self.posXline2Right, self.line2PosY), size=(self.widthLine2Right, self.line2sizeY), font=1, color=self.colorLine2, color_sel=self.colorSelLine2, flags=RT_HALIGN_RIGHT | self.alignVertLine2, text="%s" % item.genre))
		return res

	def applySkin(self, desktop, parent):
		itemSkin = YampListSkin(parent.scale, {"itemFont0": "Regular;28", "itemFont1": "Regular;21"} | self.DEFAULTS, {"itemFont0": "Regular;18", "itemFont1": "Regular;16"} | self.DEFAULTS)
		self.skinAttributes = itemSkin.takeAttributes(self.skinAttributes)
		values = itemSkin.values
		self.itemFont0 = itemSkin.getFont("itemFont0")
		self.itemFont1 = itemSkin.getFont("itemFont1")
		self.l.setFont(0, self.itemFont0)
		self.l.setFont(1, self.itemFont1)
		self.font0h = int(fontRenderClass.getInstance().getLineHeight(self.itemFont0))
		self.font1h = int(fontRenderClass.getInstance().getLineHeight(self.itemFont1))
		self.parItemSizeLine1exist = bool(values["itemSizeLine1"])
		self.parHeightLine2exist = bool(values["itemHeightLine2"])
		self.line1sizeX, self.line1sizeY = itemSkin.getPair("itemSizeLine1") if self.parItemSizeLine1exist else (0, 0)
		self.line2sizeY = itemSkin.getY("itemHeightLine2") if self.parHeightLine2exist else int(self.font1h * 1.05)
		self.line1PosX, self.line1PosY = itemSkin.getPair("itemPosLine1") if values["itemPosLine1"] else (0, int(self.font0h * 0.01) + 1)
		self.line2PosX, self.line2PosY = itemSkin.getPair("itemPosLine2") if values["itemPosLine2"] else (itemSkin.scaleValue(40, 0), int(self.font0h * 1.05 + self.font1h * 0.05) + 1)
		self.widthLine1Right = itemSkin.getX("itemWidthLine1R")
		self.widthLine2Right = itemSkin.getX("itemWidthLine2R")
		self.posXline1Right = self.line1sizeX - self.widthLine1Right
		self.posXline2Right = self.line1sizeX - self.widthLine2Right
		vertical = {"top": RT_VALIGN_TOP, "bottom": RT_VALIGN_BOTTOM}
		self.alignVertLine1 = vertical.get(values["itemVAlignLine1"].lower(), RT_VALIGN_CENTER)
		self.alignVertLine2 = vertical.get(values["itemVAlignLine2"].lower(), RT_VALIGN_CENTER)
		self.parItemCol1exist = bool(values["itemColorLine1"])
		self.parItemColSel1exist = bool(values["itemColorSelLine1"])
		self.colorLine1 = self.getColor(values["itemColorLine1"] or "#FFFFFF")
		self.colorSelLine1 = self.getColor(values["itemColorSelLine1"] or "#FFFFFF")
		self.colorLine2 = self.getColor(values["itemColorLine2"])
		self.colorSelLine2 = self.getColor(values["itemColorSelLine2"])
		return GUIComponent.applySkin(self, desktop, parent)

	def postWidgetCreate(self, instance):
		instance.setContent(self.l)
		instance.selectionChanged.get().append(self.selectionChanged)
		if self.enableWrapAround:
			self.instance.setWrapAround(True)

	def preWidgetRemove(self, instance):
		instance.setContent(None)
		instance.selectionChanged.get().remove(self.selectionChanged)

	def selectionChanged(self):
		for f in self.onSelectionChanged:
			f()

	def updateList(self):
		self.l.setList(self.list)

	def moveToIndex(self, index):
		self.instance.moveSelectionTo(index)

	def append(self, item):
		self.list.append((item,))

	def selectionEnabled(self, enabled):
		if self.instance is not None:
			self.instance.setSelectionEnable(enabled)

	def pageUp(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.pageUp)

	def pageDown(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.pageDown)

	def up(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.moveUp)

	def down(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.moveDown)

	def getSelection(self):
		return self.l.getCurrentSelection() and self.l.getCurrentSelection()[0]

	def getSelectionIndex(self):
		return self.l.getCurrentSelectionIndex()

	def getDatabaseList(self):
		return self.list

	def setMode(self, mode):
		self.mode = mode

	def setLines(self, lines):
		self.lines = lines
		if self.parItemSizeLine1exist:
			self.myItemHeightF = self.line1sizeY
		else:
			self.myItemHeightF = self.font0h * 1.1
			self.line1sizeY = int(self.font0h * 1.05)
		if self.lines == 2:
			self.myItemHeightF += self.line2sizeY if self.parHeightLine2exist else self.font1h * 1.1
		self.l.setItemHeight(int(self.myItemHeightF))

	def setTitle(self, title):
		self.title = title

	def __len__(self):
		return len(self.list)

	def getColor(self, colString):
		try:
			return parseColor(colString).argb()
		except Exception:
			return 0xFF0000


class DblistStackEntry:
	def __init__(self, mode=0, query=-1, selIndex=0, menutitle="", queryString=""):
		self.mode = mode
		self.query = query
		self.selIndex = selIndex
		self.menutitle = menutitle
		self.queryString = queryString


class DblistEntryComponent:
	def __init__(self, text="", nav=False, title="", artist="", albmartist="", album="", genre="", filename="", length="", date="", tracknr=-1, titleID=0, artistID=0, albumID=0, genreID=0, dateID=0, ref=""):
		self.text = text
		self.nav = nav
		self.title = title
		self.artist = artist
		self.album = album
		self.genre = genre
		self.filename = filename
		self.length = length
		self.date = "%s" % date if date is not None else ""
		self.tracknr = tracknr
		self.titleID = titleID
		self.artistID = artistID
		self.albumID = albumID
		self.genreID = genreID
		self.dateID = dateID
		self.ref = ref
