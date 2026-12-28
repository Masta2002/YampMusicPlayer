#######################################################################
#
# YAMP - Yet Another Music Player - time of the title for the skins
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

from Components.Sources.Source import Source


class YampSongPosition(Source):
	"""For the converter ServicePosition. session.CurrentService would show the time of the whole file for a title of a cue sheet."""

	def __init__(self, yamp):
		Source.__init__(self)
		self.yamp = yamp
		self.service = self  # is asked for seek() by the converter

	def seek(self):
		return self

	def cueSheet(self):
		return None

	def getLength(self):
		return (0, self.yamp.getSeekData()[0])

	def getPlayPosition(self):
		return (0, self.yamp.getSeekData()[1])

	def isCurrentlySeekable(self):
		return 1

	def destroy(self):
		self.yamp = self.service = None
		Source.destroy(self)
