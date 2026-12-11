"""
.. inheritance-diagram:: pyopus.plotter.manager
    :parts: 1
	
**Manager for Matplotlib plot windows**

The graphical part (PySide6 + MatPlotLib) is running in a thread and the 
part that issues the plotting commands (defined in the 
:mod:`~pyopus.plotter.interface` module) runs in the main thread (or process). 

The main thread uses a :class:`QPController` object for sending and receiving 
messages from the graphical thread. The messages are sent to the GUI by 
calling the ``processMessage()`` method of a :class:`QPController` object 
via a meta object. A :class:`queue.Queue` object is used for sending the 
response back to the main thread. On the graphical thread's side a 
:class:`QPControlWindow` widget is handling the received commands. 
"""

import threading
import queue
import pickle
import traceback
import time
import os
import sys

from .. import PyOpusError


__all__ = [ 'QPController' ]


#
# Exit handling.
#
# QApplication lives in the GUI thread. At interpreter exit PySide destroys
# it from the main thread which crashes Qt (segfault). Therefore once the GUI
# is started we exit with os._exit() before PySide's cleanup runs.
# os._exit() skips Python's final cleanup so we flush stdout/stderr first.
# Uncaught exceptions are recorded by a chained sys.excepthook so that the
# process exits with status 1 in that case (traceback is printed by the
# previous hook as usual). The status passed to sys.exit() is not visible
# in an atexit handler, so in that case the exit status is 0.
#

_exitHandlerInstalled=False
_uncaughtException=False

def _recordingExcepthook(prevHook):
	def hook(etype, value, tb):
		global _uncaughtException
		_uncaughtException=True
		prevHook(etype, value, tb)
	return hook

def _exitWithoutQtCleanup():
	for stream in (sys.stdout, sys.stderr):
		try:
			if stream is not None:
				stream.flush()
		except Exception:
			pass
	os._exit(1 if _uncaughtException else 0)

def _installExitHandler():
	"""
	Installs the exit handler. Must be called after PySide was imported so
	that the handler runs before PySide's own atexit cleanup (atexit
	handlers run in reverse order of registration).
	"""
	global _exitHandlerInstalled

	if _exitHandlerInstalled:
		return

	import atexit
	sys.excepthook=_recordingExcepthook(sys.excepthook)
	atexit.register(_exitWithoutQtCleanup)
	_exitHandlerInstalled=True


#
# Entry point of the GUI thread. Creates QApplication and QPControlWindow. 
#

def GUIentry(args, queue, lock):
	"""
	Entry point of the GUI thread. 
	
	This function creates a :class:`QPControlWindow` object and starts the 
	GUI application's main loop. *queue* is the queue that is used for 
	returning values from the GUI. Commands are sent to the GUI by emitting
	signals from a :class:`QPController` object whose ``messagePoster`` 
	signal is connected to the ``processMessage`` slot of the 
	:class:`QPControlWindow` object. 
	
	*lock* is a :class:`threading.Lock` object for preventing the main thread 
	from messing with gui data while gui events are handled. 
	"""
	
	# Importing takes place in GUI thread
	# messagePoster signal will be created in the GUI thread
	# app.exec_ must be called in the thread where app was created. 
	from PySide6.QtWidgets import QApplication
	from .controlw import QPControlWindow
	
	app=QApplication(args)
	# Use the same compact style on all platforms, unless the user chose one
	if not os.environ.get("QT_STYLE_OVERRIDE"):
		app.setStyle("Fusion")

	running=True
	
	w=QPControlWindow(None, queue=queue, lock=lock)
	
	w.show()
	w.raise_()
	
	# Send the QPControlWindow object to the main thread
	# so that we can connect to its slots
	queue.put(w, True)
	queue.put(app, True)
	
	# Enter GUI main loop. 
	app.exec()
	
	# At the end of tghe GUi main loop send True via response queue. 
	# The join() method blocks until it receives this value. 
	queue.put(True, True)
	
#
# QPController running in main thread. Starts/stops gui thread. 
#

class QPController(object):
	"""
	This is the controller responsible for sending commands to the GUI 
	and collection responses. 
	
	*args* are passed to the :func:`GUIentry` function which forwards 
	them as command line arguments to the :class:`QApplication` object. 
	"""
	
	def __init__(self, args=[]):
		# QObject.__init__(self)
		
		self.controlWindow=None
		self.responseQueue=queue.Queue(-1)
		self.lock=threading.Lock()
		self.locked=False
		self.guiThread=None
	
	# Qt stuff will be imported after the GUI thread starts. 
	QtCore=None
	
	def startGUI(self):
		"""
		Starts the GUI thread. 
		"""
		_, fn = os.path.split(__file__)
		if not self.checkIfAlive():
			self.guiThread=threading.Thread(
				target=GUIentry, args=[[fn], self.responseQueue, self.lock]
			)
			self.guiThread.daemon=True
			self.guiThread.start()
			# Get the control app from the GUI (wait for thread to start)
			self.controlWindow=self.responseQueue.get(True)
			self.app=self.responseQueue.get(True)
			# Get meta object for the control app
			self.cwMetaObj=self.controlWindow.metaObject()
			# Get meta methods 
			self.cwMetaProcessMessage=self.cwMetaObj.method(
				self.cwMetaObj.indexOfMethod(
					# normalizedSignature() returns QByteArray, indexOfMethod() needs str in PySide6
					self.cwMetaObj.normalizedSignature("processMessage(PyObject)").data().decode("utf-8")
				)
			)
			
			#print(self.cwMetaProcessMessage)
			#print("gaga", self.cwMetaFigureDraw.typeName())
			
		# Import Qt stuff locally after the GUI is running and Qt was imported in the GUI thread. 
		# This way the GUI thread will be the Qt main thread. 
		from PySide6 import QtCore #, PyObject
		self.QtCore=QtCore
		# Q_ARG(object, ...) with QMetaMethod.invoke() does not work in PySide6
		# (no QMetaType for a Python object). Use a signal of a helper object
		# connected to the control window's processMessage() slot with
		# a queued connection instead.
		# The response is picked up from the response queue in postMessage(),
		# so there is no need for a blocking connection.
		class MessagePoster(QtCore.QObject):
			post=QtCore.Signal(object)

		self.poster=MessagePoster()
		self.poster.post.connect(
			self.controlWindow.processMessage,
			QtCore.Qt.ConnectionType.QueuedConnection
		)

		# Avoid the crash in PySide's cleanup at interpreter exit.
		_installExitHandler()

	def checkIfAlive(self):
		"""
		Returns ``True`` if the GUI thread is running. 
		"""
		if self.guiThread is not None: 
			if self.guiThread.is_alive():
				return True
			else: 
				self.guiThread=None
				return False
		else:
			return False

	def stopGUI(self):
		"""
		Stops the GUI thread by sending it the ``exit`` command. 
		"""
		resp=self.postMessage({
				'cmd':['plot', 'exit'], 
				'args': [], 
				'kwargs': {}
			}
		)
		
	def join(self):
		"""
		Waits for the GUI thread to finish. 
		
		:obj:`KeyboardInterrupt` and :obj:`SystemExit` are caught and the GUI 
		is stopped upon which the exception is re-raised. 
		"""
		# Wait for and object to be received via response queue indicating that the control window was closed
		self.responseQueue.get(True)

		# Exit at interpreter shutdown is handled by the handler installed
		# in startGUI() (see _exitWithoutQtCleanup()).

	def postMessage(self, message): 
		"""
		This is the function that is invoked for every command that is sent 
		to the GUI. It invokes the processMessage() method of the control window 
		via a meta object and picks up the return value from the response queue. 
		"""
		if self.checkIfAlive():
			# Queued signal, processMessage() runs in the GUI thread
			self.poster.post.emit(message)
			response=self.responseQueue.get()
			return response
		else:
			return None
		
	def figureAlive(self, tag):
		"""
		Checks if the window of the given :class:`Figure` is still open. 
		"""
		try:
			retval=self.controlWindow.figureAlive(tag)
		except (KeyboardInterrupt, SystemExit):
			# Re-reaise these two exceptions
			raise
		except:
			# Everything else is an error
			raise PyOpusError("Matplotlib GUI thread is not running.")
		
		return retval
		
	def figureDraw(self, tag):
		"""
		Forces redrawing of the given :class:`Figure`. 
		"""
		try:
			self.controlWindow.figureDraw(tag)
		except (KeyboardInterrupt, SystemExit):
			# Re-reaise these two exceptions
			raise
		except:
			# Everything else is an error
			raise PyOpusError("Matplotlib GUI thread is not running.")
	
	def lockGUI(self):
		"""
		Marks the beginning of a section of code where Matplotlib API calls are 
		made. Locking prevents these calls from interfering with the PySide6
		event loop and crashing the application. 
		"""
		# Lock if not already locked
		if not self.locked:
			# print("Locking GUI")
			self.locked=True
			self.lock.acquire(True)
	
	def unlockGUI(self):
		"""
		Marks the end of a section of code where Matplotlib API calls are made. 
		It reenables the PySide6 event loop.
		"""
		if self.locked:
			# print("Unlocking GUI")
			self.lock.release()
			self.locked=False
			

if __name__=='__main__':
	import sys

	c=QPController()
	c.startGUI()
	
	ret=c.postMessage({
			'cmd':['plot', 'new'], 
			'args': [], 
			'kwargs': {}
		})
	print(ret)
	
	c.join()
	
