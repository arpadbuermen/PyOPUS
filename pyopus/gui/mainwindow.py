# Under windows 7, copy /Python27/Lib/site-packages/PySide6/libEGL.dll to /Windows/System32
# Without this the gui won't start

from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *

from .values import version
from .logview import *
from .resview import *
from .logger import *
from .hostseditor import *
from .treeedit import *
from .values import blankProject
from .fstools import *
from .tasksmonitor import *
from . import guiglobals
from .. import __version__ as libVersion
from .fixproject import *
from .convert import *

from .dumptools import dumpProject, getVariables, writeFiles, QPDumpError
from .tasks import taskTitle, taskDumper
from .mpidump import *
from .taskctl import dumpTask, launchTask, requestStop, unlockTask, TaskCtlError, runActions, unlockStates

from .treeitems import QPTreeItemProjectRoot, QPTreeItemTasksRoot, taskItemTypes

from .. import PyOpusError

from copy import deepcopy
import json, shutil, os, os.path, datetime, subprocess, signal, sys, json, platform, time
from pprint import pprint

__all__ = [ 'QPMainWindow', 'mainWindow' ]

class QPTabWidget(QTabWidget):
	def __init__(self, parent=None):
		QTabWidget.__init__(self, parent)
	
	
class QPMainWindow(QMainWindow):
	def __init__(self, parent=None, *args):
		QMainWindow.__init__(self, parent, *args)
		# Project file name (without path, assume it is in the working directory)
		self.projectFileName=None
		
		# Project data
		self.data=None
		
		self.activeTaskName=None
		
		# Modified widgets
		self.changedWidgets=set()
		
		# Widget to tab title mapper
		self.tabTitle={}
		
		# Create task monitor
		guiglobals.tasksMonitor=QPTasksMonitor()
		guiglobals.tasksMonitor.setCheckPeriod(2000)
		
		# Create splitter 
		self.splitter=QSplitter(Qt.Orientation.Vertical, parent=self)

		# Splitter minimum size is 40% of screen size
		# QDesktopWidget does not exist in Qt6
		ag=QGuiApplication.primaryScreen().availableGeometry()
		self.splitter.setMinimumSize(int(ag.width()*0.4), int(ag.height()*0.4))
		
		# Create logger 
		self.loggerWidget=QPLogger(self)
			
		# Create tab widget
		self.tabWidget=QTabWidget()
		self.tabWidget.setMovable(True)
		self.tabWidget.setTabsClosable(True)
		
		self.tabWidget.tabCloseRequested.connect(self.handleTabCloseRequest)
		self.tabWidget.tabBarClicked.connect(self.onTabBarClicked)
		
		# Create project widget 
		self.projectWidget=QPTreeEdit(self.loggerWidget, parent=self)
		self.projectWidget.projectChanged.connect(self.handleWidgetChanged)
		
		self.projectWidget.requestAction.connect(self.handleRequestAction)
		
		# Create tasks widget
		self.tasksWidget=QPTreeEdit(self.loggerWidget, parent=self)
		self.tasksWidget.projectChanged.connect(self.handleWidgetChanged)
		
		self.tasksWidget.requestAction.connect(self.handleRequestAction)
		
		# Clear project changed flas
		self.markProjectUnmodified()
		
		# Populate tabs
		projI=self.addTab(self.projectWidget, QIcon(":resources/project.png"), "Project")
		taskI=self.addTab(self.tasksWidget, QIcon(":resources/design.png"), "Design Tasks")
		
		# TODO: load window layout from ini file
		
		#  No close button for project and tasks tabs
		self.tabWidget.tabBar().setTabButton(projI, QTabBar.ButtonPosition.RightSide, None)
		self.tabWidget.tabBar().setTabButton(taskI, QTabBar.ButtonPosition.RightSide, None)
							  
		# Populate splitter
		self.splitter.addWidget(self.tabWidget)
		self.splitter.addWidget(self.loggerWidget)
		
		# Set central widget
		self.setCentralWidget(self.splitter)
		
		# Create status bar 
		sb=self.statusBar()
		
		self.activeTaskStatusWidget=QLabel("")
		self.totalNcpuWidget=QLabel("")
		
		sb.addPermanentWidget(self.activeTaskStatusWidget)
		w=QWidget()
		w.setFixedWidth(10)
		sb.addPermanentWidget(w, 0)
		sb.addPermanentWidget(self.totalNcpuWidget)
		
		self.cursorPositionWidget=QLabel("")
		sb.addWidget(self.cursorPositionWidget)
		
		# Enable cursor position monitoring
		self.projectWidget.cursorPosition.connect(self.displayCursorPosition)
		self.tasksWidget.cursorPosition.connect(self.displayCursorPosition)
		
		# Enable active task detection
		self.tasksWidget.selectedItemsChanged.connect(self.handleTaskSelectionChanged)
		
		# Create actions
		self.createActions()
		
		# Print Python intepreter
		self.log(f"Using Python interpreter version '{sys.version}' from '{sys.executable}'.")
		
		# Print PyOPUS version and origin
		import pyopus as _testimport
		self.log(f"PyOPUS version {libVersion} from '{_testimport.__file__}'.")
		
		# Load GUI config
		self.readGUIConfig()
		
		guiglobals.tasksMonitor.taskStatusChanged.connect(self.handleTaskStatusChanged)
		guiglobals.tasksMonitor.hostsListChanged.connect(self.handleHostsListChanged)
		
		# self.viewHosts()
	
	def addTab(self, widget, icon, title):
		self.tabTitle[widget]=title
		return self.tabWidget.addTab(widget, icon, title)
		
	def removeTab(self, ndx):
		# Get widget
		widget=self.tabWidget.widget(ndx)
		
		if widget is not None:
			# Valid widget
			if type(widget) is QPResultsViewer:
				# Results widget
				# Disconnect cursor position notifications
				widget.cursorPosition.disconnect(self.displayCursorPosition)
				# Disconnect crosshair position notifications
				widget.crosshairPosition.disconnect(self.displayCrosshairPosition)
				# Disconnect change notifications
				widget.projectChanged.disconnect(self.handleWidgetChanged)
			
			# Mark widget unmodified 
			self.markWidgetUnmodified(widget)
			
			# Remove from widget to title mapper
			if widget in self.tabTitle:
				del self.tabTitle[widget]
			
			# Widget cleanup
			widget.destroy()
		
		# Remove tab
		self.tabWidget.removeTab(ndx)
			
	def createActions(self):
		self.fileMenu=self.menuBar().addMenu("&File")
		
		newAction=QAction("&New", self)
		newAction.setShortcuts(QKeySequence.StandardKey.New)
		newAction.setStatusTip("Create a new project")
		newAction.triggered.connect(self.newProject)
		self.fileMenu.addAction(newAction)
		
		openAction=QAction("&Open", self)
		openAction.setShortcuts(QKeySequence.StandardKey.Open)
		openAction.setStatusTip("Open an existing project")
		openAction.triggered.connect(self.openFile)
		self.fileMenu.addAction(openAction)
		
		self.saveAction=QAction("&Save", self)
		self.saveAction.setShortcuts(QKeySequence.StandardKey.Save)
		self.saveAction.setStatusTip("Save project/postprocessing")
		self.saveAction.triggered.connect(self.save)
		self.fileMenu.addAction(self.saveAction)
		
		saveasAction=QAction("Save Project &As...", self)
		saveasAction.setStatusTip("Save project under a new name")
		saveasAction.triggered.connect(self.saveAs)
		self.fileMenu.addAction(saveasAction)
		
		self.saveAllAction=QAction("Save A&ll", self)
		self.saveAllAction.setShortcut(QKeySequence("CTRL+L"))
		self.saveAllAction.setStatusTip("Save all files")
		self.saveAllAction.triggered.connect(self.saveAll)
		self.fileMenu.addAction(self.saveAllAction)
		
		self.fileMenu.addSeparator()
		
		exitAction=QAction("E&xit", self)
		exitAction.triggered.connect(self.close)
		self.fileMenu.addAction(exitAction)
		
		
		self.viewMenu=self.menuBar().addMenu("&View")
		
		viewProjectAction=QAction("Project", self)
		viewProjectAction.setShortcut(QKeySequence("F3"))
		viewProjectAction.setStatusTip("View project")
		viewProjectAction.triggered.connect(self.viewProject)
		self.viewMenu.addAction(viewProjectAction)
		
		viewTasksAction=QAction("Design tasks", self)
		viewTasksAction.setShortcut(QKeySequence("F4"))
		viewTasksAction.setStatusTip("View design tasks")
		viewTasksAction.triggered.connect(self.viewTasks)
		self.viewMenu.addAction(viewTasksAction)
		
		viewHostsAction=QAction("MPI hosts", self)
		viewHostsAction.setShortcut(QKeySequence("F8"))
		viewHostsAction.setStatusTip("View MPI hosts")
		viewHostsAction.triggered.connect(self.viewHosts)
		self.viewMenu.addAction(viewHostsAction)
		
		self.viewMenu.addSeparator()
		
		clearLogAction=QAction("Clear GUI messages", self)
		clearLogAction.setStatusTip("Clear GUI messages")
		clearLogAction.triggered.connect(self.clearLog)
		self.viewMenu.addAction(clearLogAction)
		
		
		self.taskMenu=self.menuBar().addMenu("&Task")
		
		self.newTaskAction=QAction("Create", self)
		# self.newTaskAction.setShortcut(QKeySequence("F5"))
		self.newTaskAction.setStatusTip("Create new task at the end of task tree")
		self.newTaskAction.triggered.connect(self.createNewTask)
		self.taskMenu.addAction(self.newTaskAction)
		
		self.startTaskAction=QAction("Start", self)
		self.startTaskAction.setShortcut(QKeySequence("F5"))
		self.startTaskAction.setStatusTip("Start task with 1 CPU")
		self.startTaskAction.triggered.connect(self.startActiveTask)
		self.taskMenu.addAction(self.startTaskAction)
		
		self.startTaskMPIAction=QAction("Start (parallel)", self)
		self.startTaskMPIAction.setShortcut(QKeySequence("Shift+F5"))
		self.startTaskMPIAction.setStatusTip("Start task on a cluster of CPUs")
		self.startTaskMPIAction.triggered.connect(self.startActiveTaskMPI)
		self.taskMenu.addAction(self.startTaskMPIAction)
		
		self.stopTaskAction=QAction("Stop", self)
		self.stopTaskAction.setShortcut(QKeySequence("Shift+F9"))
		self.stopTaskAction.setStatusTip("Stop task")
		self.stopTaskAction.triggered.connect(self.stopActiveTask)
		self.taskMenu.addAction(self.stopTaskAction)
		
		self.taskLogAction=QAction("View log", self)
		self.taskLogAction.setShortcut(QKeySequence("F6"))
		self.taskLogAction.setStatusTip("View task log")
		self.taskLogAction.triggered.connect(self.viewActiveTaskLog)
		self.taskMenu.addAction(self.taskLogAction)
		
		self.taskResultsAction=QAction("View results", self)
		self.taskResultsAction.setShortcut(QKeySequence("F7"))
		self.taskResultsAction.setStatusTip("View task results")
		self.taskResultsAction.triggered.connect(self.viewActiveTaskResults)
		self.taskMenu.addAction(self.taskResultsAction)
		
		self.unlockTaskAction=QAction("Unlock", self)
		self.unlockTaskAction.setStatusTip("Unlock task")
		self.unlockTaskAction.triggered.connect(self.unlockActiveTask)
		self.taskMenu.addAction(self.unlockTaskAction)
		
		
		self.menuBar().addSeparator()
		self.helpMenu=self.menuBar().addMenu("&Help")
		
		aboutAction=QAction("About PyOPUS GUI", self)
		aboutAction.setStatusTip("Show the application's About box")
		aboutAction.triggered.connect(self.about)
		self.helpMenu.addAction(aboutAction)
	
	def enableTaskActions(self):
		if self.activeTaskName is None:
			status=None
		else:
			status=guiglobals.tasksMonitor.state(self.activeTaskName)
		if status in ["error", "starting", "stopping", "lost"]:
			self.startTaskAction.setEnabled(False)
			self.startTaskMPIAction.setEnabled(False)
			self.stopTaskAction.setEnabled(False)
		elif status in ["running"]:
			self.startTaskAction.setEnabled(False)
			self.startTaskMPIAction.setEnabled(False)
			self.stopTaskAction.setEnabled(True)
		elif status in ["finished", "ready"]:
			self.startTaskAction.setEnabled(True)
			self.startTaskMPIAction.setEnabled(True)
			self.stopTaskAction.setEnabled(False)
		else:
			self.startTaskAction.setEnabled(True)
			self.startTaskMPIAction.setEnabled(True)
			self.stopTaskAction.setEnabled(False)

		if self.activeTaskName is not None:
			self.taskLogAction.setEnabled(True)
			self.taskResultsAction.setEnabled(True)
		else:
			self.taskLogAction.setEnabled(False)
			self.taskResultsAction.setEnabled(False)
			
		# Same rule as pyog --unlock without --force
		self.unlockTaskAction.setEnabled(status in unlockStates)
	
	def findTaskByName(self, name):
		
		for ii in range(len(self.data["tasks"])):
			if self.data["tasks"][ii][0] == name:
				return ii
		
		return None
		
	def startTask(self, mpi=False):
		name=self.activeTaskName
		
		# Find task entry
		ndx=self.findTaskByName(name)
		if ndx is None:
			return
		taskData=self.data['tasks'][ndx]
		
		# Check if subfolder exists
		info=fileInfo(name)

		if info['type'] is not None:
			# Exists
			confirmed=False
			if info['type']=='dir':
				# Folder
				if (
					QMessageBox.question(
						None,
						"Folder exists, confirm delete",
						"Folder '"+name+"' exists. By proceeding you will delete it along with all the results it contains. \nAre you sure?",
						QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No
					) == QMessageBox.StandardButton.Yes
				):
					confirmed=True
			else:
				# File
				if (
					QMessageBox.question(
						None,
						"File exists, confirm delete",
						"File '"+name+"' exists. By proceeding you will delete it. \nAre you sure?",
						QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No
					) == QMessageBox.StandardButton.Yes
				):
					confirmed=True

			if not confirmed:
				self.startTaskAction.setEnabled(True)
				self.startTaskMPIAction.setEnabled(guiglobals.mpiSupported)
				return

			self.log("\nPreparing folder and files for running task '"+name+"'.")

		# Remove old folder/file, dump the task
		try:
			dumpTask(self.data, taskData, mpi, self.log)
		except QPDumpError as e:
			# Enable start button again (we failed)
			self.startTaskAction.setEnabled(True)
			self.startTaskMPIAction.setEnabled(guiglobals.mpiSupported)
			self.log(str(e), isError=True)
			return

		# Spawn, do not wait for the process
		launchTask(name, mpi, self.log)
		guiglobals.tasksMonitor.poll([name])

		# Stop button will be enabled automatically when the run starts

	def stopTask(self, name):
		# Disable stop action
		if name==self.activeTaskName:
			self.stopTaskAction.setEnabled(False)
		
		# Engine pid recorded by the tasks monitor
		pid=guiglobals.tasksMonitor.status.get(name, {}).get('pid')

		# Mark task as stopping, send SIGTERM
		try:
			requestStop(name, pid, self.log)
		except TaskCtlError as e:
			self.stopTaskAction.setEnabled(True)
			self.log("Failed to terminate task '"+name+"'. Terminate and delete lock.* files manually.", isError=True)

		guiglobals.tasksMonitor.poll([name])
	
	@Slot()
	def createNewTask(self):
		if self.tasksWidget.createNewLastToplevelChild():
			# Activate tasks tab if a new task was created
			self.viewTasks()
	
	@Slot()
	def startActiveTask(self):
		if self.activeTaskName is not None:
			self.startTask(mpi=False)
	
	@Slot()
	def startActiveTaskMPI(self):
		if self.activeTaskName is not None:
			self.startTask(mpi=True)
	
	@Slot()
	def stopActiveTask(self):
		if self.activeTaskName is not None:
			self.stopTask(self.activeTaskName)
	
	@Slot()
	def unlockActiveTask(self):
		if guiglobals.tasksMonitor.state(self.activeTaskName) not in unlockStates:
			self.log("Only lost tasks and tasks with inconsistent lock files can be unlocked.", isError=True)
			return
		if (
			QMessageBox.warning(
				None, 
				"Warning. Unlocking a task.", 
				"A task is unlocked by deleting its lock files and hosts list. \n"+
				"Task results can become corrupted if you restart the task before \n"+
				"all processes writing to its folder are finished. \n\n"+
				"Do you want to unlock task '"+self.activeTaskName+"'?", 
				QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No
			) == QMessageBox.StandardButton.Yes
		):
			name=self.activeTaskName
			try:
				unlockTask(name)
			except TaskCtlError as e:
				self.log(str(e), isError=True)

	def viewTaskLog(self, name):
		self.logTab(
			os.path.realpath(os.path.join(name, name+".log"))
		)

	def viewTaskResults(self, name):
		self.resultsTab(
			# os.path.realpath(os.path.join(name, name+".sqlite"))
			name+".sqlite"
		)

	@Slot()
	def viewActiveTaskLog(self):
		if self.activeTaskName is not None:
			self.viewTaskLog(self.activeTaskName)

	@Slot()
	def viewActiveTaskResults(self):
		if self.activeTaskName is not None:
			self.viewTaskResults(self.activeTaskName)
	
	@Slot(str)
	def handleTaskStatusChanged(self, name):
		if name==self.activeTaskName:
			self.updateTaskStatus()
			self.updateCPUstatus()
			self.enableTaskActions()
		
		# Get status
		status=guiglobals.tasksMonitor.state(name)
		# Write to log window
		if status=="running":
			self.log("Task '"+name+"' started.")
		elif status=="finished":
			if guiglobals.tasksMonitor.exitStatus(name)==0:
				self.log("Task '"+name+"' finished.")
			else:
				self.log("Task '"+name+"' was interrupted.")
		elif status=="lost":
			self.log("Task '"+name+"' is lost (its launcher is gone).", isError=True)

		
	@Slot()
	def handleHostsListChanged(self):
		self.updateCPUstatus()
	
	def findTaskItemParent(self, item):
		while True:
			pItem=item.parent()
			if pItem is None:
				break
			if type(pItem) in taskItemTypes:
				return pItem
			item=pItem
		
		return None
	
	def updateTaskStatus(self):
		# Check if task name is unique
		if self.activeTaskName is not None:
			names=[t[0] for t in self.data["tasks"]]
			if names.count(self.activeTaskName)>1:
				# Name not unique
				self.activeTaskName=None
			
		if self.activeTaskName is not None:
			ncpu=guiglobals.tasksMonitor.taskCPUCount(self.activeTaskName)
			ncpu=0 if ncpu is None else ncpu
			status=guiglobals.tasksMonitor.state(self.activeTaskName)
			if status=="finished" and guiglobals.tasksMonitor.exitStatus(self.activeTaskName)!=0:
				status="was interrupted"
			if status is None:
				statusTxt = f"Active task '{self.activeTaskName}'"
					
			elif status=="ready":
				statusTxt = f"Active task '{self.activeTaskName}' ready to be started"
			elif status=="lost":
				if guiglobals.tasksMonitor.engineAlive(self.activeTaskName):
					pid=guiglobals.tasksMonitor.pid(self.activeTaskName)
					statusTxt = f"Active task '{self.activeTaskName}' is lost, engine still running (pid {pid})"
				else:
					statusTxt = f"Active task '{self.activeTaskName}' is lost (stale lock files), use Unlock"
			else:
				statusTxt = f"Active task '{self.activeTaskName}' {status}"
			if ncpu>0:
				statusTxt += f", using {ncpu} CPU(s)"
			statusTxt+=""
		else:
			statusTxt="No active task"
		
		self.activeTaskStatusWidget.setText(statusTxt)
	
	def updateCPUstatus(self):
		cpuAvail=guiglobals.availableCPUcount()
		cpuFree=cpuAvail-guiglobals.tasksMonitor.usedCPUCount()
		if cpuFree<0:
			cpuFree=0
		self.totalNcpuWidget.setText(f"{cpuFree}/{cpuAvail} CPU(s) free")
		
	@Slot(list)
	def handleTaskSelectionChanged(self, items): 
		# One item which is a task
		if len(items)==1:
			item=items[0]
			if type(item) in taskItemTypes:
				taskItem=item
			else:
				taskItem=self.findTaskItemParent(item)
		elif len(items)>1:
			# Multiple items, look for common parent task
			taskItem=self.findTaskItemParent(items[0])
		else:
			taskItem=None
		
		# Task name
		self.activeTaskName=taskItem.name().strip() if taskItem is not None else None

		self.updateTaskStatus()
		self.updateCPUstatus()
		self.enableTaskActions()
		
	@Slot(int, int)
	def displayCursorPosition(self, l, c):
		if l<0 or c<0:
			self.cursorPositionWidget.setText("")
		else:
			self.cursorPositionWidget.setText(f"Row {l+1}, Column {c+1}")
	@Slot(str, object, object)
	def displayCrosshairPosition(self, name, x, y):
		if x is None or y is None:
			self.cursorPositionWidget.setText("")
		else:
			self.cursorPositionWidget.setText(f"{name} @ x={x:e} y={y:e}")
			
	@Slot(int)
	def onTabBarClicked(self, ndx):
		# Force commit of current tab before a tab is switched or closed
		atNdx=self.tabWidget.currentIndex()
		if atNdx>=0:
			self.tabWidget.widget(atNdx).forceCommit()
		
	def markProjectUnmodified(self):
		# Remove project widget and tasks widget from changedWidgets
		self.markWidgetUnmodified(self.projectWidget)
		self.markWidgetUnmodified(self.tasksWidget)
	
	def markProjectModified(self):
		# Remove project widget and tasks widget from changedWidgets
		self.markWidgetModified(self.projectWidget)
		self.markWidgetModified(self.tasksWidget)
	
	@Slot(str, object)
	def handleRequestAction(self, action, args):
		if action=="open log":
			self.logTab(args[0])
		if action=="open results":
			self.resultsTab(args[0])
	
	def logTab(self, realPath):
		# Extract file name
		base, fileName = os.path.split(realPath)
		
		# Find tab
		tabI=self.findLogTab(realPath)
		
		if tabI<0:
			lv=QPLogViewer(realPath, self.loggerWidget, parent=self)
			tabI=self.addTab(
				lv, QIcon(":resources/log.png"), fileName
			)
			self.log("Opened log file '"+realPath+"'.")
		
		# Activate tab
		self.tabWidget.setCurrentIndex(tabI)
	
	def resultsTab(self, realPath):
		# Find corresponding task
		realPath=os.path.realpath(realPath)
		
		# Extract file name
		base, fileName = os.path.split(realPath)
		
		# Find tab
		tabI=self.findResultsTab(realPath)
		
		if tabI<0:
			rv=QPResultsViewer(realPath, self.loggerWidget, parent=self)
			
			# Receive notifications of changes in widget
			rv.projectChanged.connect(self.handleWidgetChanged)
		
			tabI=self.addTab(
				rv, QIcon(":resources/results.png"), fileName
			)
			rv.cursorPosition.connect(self.displayCursorPosition)
			rv.crosshairPosition.connect(self.displayCrosshairPosition)
			
			self.log("Opened results file '"+realPath+"'.")
		
		# Activate tab
		self.tabWidget.setCurrentIndex(tabI)
		
	def findLogTab(self, realPath):
		# Scan all tabs
		for ii in range(self.tabWidget.count()):
			w=self.tabWidget.widget(ii)
			if type(w) is QPLogViewer and w.realPath==realPath:
				return ii
		
		return -1
	
	def findResultsTab(self, realPath):
		# Scan all tabs
		for ii in range(self.tabWidget.count()):
			w=self.tabWidget.widget(ii)
			if type(w) is QPResultsViewer and w.realPath==realPath:
				return ii
		
		return -1
	
	# Close all tabs except project and tasks
	def closeAllTabs(self):
		for ii in range(self.tabWidget.count()-1,-1,-1):
			w=self.tabWidget.widget(ii)
			if w is not self.projectWidget and w is not self.tasksWidget:
				self.handleTabCloseRequest(ii)
				
		self.log("Closed all open tabs.", isError=False)
	
	# Close all logs and results, initial tab ordering
	def resetTabs(self):
		self.closeAllTabs()
		
		ndx=self.tabWidget.indexOf(self.projectWidget)
		if ndx!=0:
			self.tabWidget.tabBar().moveTab(ndx, 0)
		
		ndx=self.tabWidget.indexOf(self.tasksWidget)
		if ndx!=1:
			self.tabWidget.tabBar().moveTab(ndx, 1)
		
		self.tabWidget.setCurrentIndex(0)
		
	@Slot(int)
	def handleTabCloseRequest(self, ndx):
		w=self.tabWidget.widget(ndx)
		if type(w) is QPResultsViewer:
			if w in self.changedWidgets:
				if self.maybeSavePostprocessing(w):
					# Remove from changed widgets
					self.markWidgetUnmodified(w)
					
					self.removeTab(ndx)
			else:
				self.removeTab(ndx)
		else:
			# Remove tab immediately
			self.removeTab(ndx)
		
	# Save GUI config to local folder as pyopusGUI.config
	def writeGUIConfig(self):
		try:
			guidata = {
				'version': version, 
				'hosts': guiglobals.hosts, 
			}
			p=os.path.realpath("pyopusgui.config")
			dtxt=json.dumps(guidata, indent=2)
			with open(p, "w") as f:
				guidata={
					'version': version, 
					'hosts': guiglobals.hosts
				}
				f.write(dtxt)
		except:
			self.log(f"Failed to save GUI config to {p}.", isError=True)
			
	def readGUIConfig(self):
		try:
			p=os.path.realpath("pyopusgui.config")
			with open(p, "r") as f:
				txt=f.read()
				guidata=json.loads(txt)
				
				convMsg, convStatus = convertConfig(guidata)
				
				if convMsg!="OK":
					self.log(f"Failed to convert config file '{p}'. Using defaults.", isError=True)
					raise PyOpusError("Conversion failed.")
				
				if convStatus:
					self.log(f"GUI config '{p}' was converted from an older format.")
					self.log("* After saving it will become incompatible with older versions of the GUI.")
				
				guiglobals.hosts=guidata['hosts']
				guiglobals.tasksMonitor.poll()
				self.updateTaskStatus()
				self.updateCPUstatus()
				self.enableTaskActions()
		
				self.log(f"GUI configuration loaded from '{p}'.")
		except:
			self.log(f"Failed to load config '{p}'. Using defaults.")
			
	def markWidgetModified(self, w):
		self.changedWidgets.add(w)
		
		# Find tab
		ndx=self.tabWidget.indexOf(w)
		if ndx>=0:
			# Add * to title
			self.tabWidget.setTabText(ndx, self.tabTitle[w]+" *")
				
		if len(self.changedWidgets)>0:
			self.setWindowModified(True)
		else:
			self.setWindowModified(False)
			
	def markWidgetUnmodified(self, w):
		self.changedWidgets.discard(w)
		
		# Find tab
		ndx=self.tabWidget.indexOf(w)
		if ndx>=0:
			# Remove * from title
			self.tabWidget.setTabText(ndx, self.tabTitle[w])
		
		if len(self.changedWidgets)>0:
			self.setWindowModified(True)
		else:
			self.setWindowModified(False)
	
	def markAllWidgetsUnmodified(self):
		self.changedWidgets=set()
		self.setWindowModified(False)
		
	@Slot()
	def handleWidgetChanged(self):
		# Mark widget modified
		self.markWidgetModified(self.sender())
		
	def findWidget(self, widget):
		for ii in range(self.tabWidget.count()):
			w=self.tabWidget.widget(ii)
			if w is widget:
				return ii
		return None
	
	def findWidgetByType(self, widgetType):
		for ii in range(self.tabWidget.count()):
			w=self.tabWidget.widget(ii)
			if type(w) is widgetType:
				return ii
		return None
	
	@Slot()
	def viewProject(self):
		# This one cannot be closed
		ii=self.findWidget(self.projectWidget)
		self.tabWidget.setCurrentIndex(ii)
				
	@Slot()
	def viewTasks(self):
		# This one cannot be closed
		ii=self.findWidget(self.tasksWidget)
		self.tabWidget.setCurrentIndex(ii)

	def selectTask(self, name):
		# Select task in the design tasks tree, making it the active task.
		# Does nothing if there is no such task. Does not change the active tab.
		ndx=self.findTaskByName(name)
		if ndx is None:
			return
		tree=self.tasksWidget.tree
		index=tree.model().index(ndx, 0, QModelIndex())
		if index.isValid():
			tree.selectionModel().setCurrentIndex(index, QItemSelectionModel.SelectionFlag.ClearAndSelect)

	@Slot()
	def viewHosts(self):
		ii=self.findWidgetByType(QPHostsEditor)
		if ii is None:
			ii=self.addTab(
				QPHostsEditor(self),
				QIcon(":resources/hosts.png"), "MPI hosts"
			)
		self.tabWidget.setCurrentIndex(ii)
	
	# Assume data is OK, overwrite current project, close all tabs
	def setProject(self, data, fileName):
		self.resetTabs()
		
		self.data=data
		self.projectFileName=fileName
		
		guiglobals.tasksMonitor.setProject(data)
		
		self.projectWidget.setRootItem(QPTreeItemProjectRoot("Project", data, data))
		self.tasksWidget.setRootItem(QPTreeItemTasksRoot(data['tasks'], data))
		
		self.updateTitle()
		
		# Project is no longer modified
		self.markProjectUnmodified()
			
		# Force poll in tasks monitor
		guiglobals.tasksMonitor.poll(sendStatusChanged=False)
		self.updateTaskStatus()
		self.updateCPUstatus()
		self.enableTaskActions()
		
	@Slot()
	def clearLog(self):
		self.loggerWidget.clear()
	
	@Slot()
	def newProject(self):
		if self.maybeSaveAll():
			# Mark all widgets unmodified so we don't get another dialog
			self.markAllWidgetsUnmodified()
			
			self.data=deepcopy(blankProject)
			self.setProject(self.data, None)
				
			self.log("Started a new blank project.")
			self.logCwd()
	
	def newNamedProject(self, fileName):
		if self.maybeSaveAll():
			# Mark all widgets unmodified so we don't get another dialog
			self.markAllWidgetsUnmodified()
			
			# Get real path
			rpath=os.path.realpath(fileName)
			
			# Split to folder and filenane
			folderName, fileName = os.path.split(rpath)
			
			# Test if folder exists
			if os.path.isdir(folderName):
				# Exists, start a new named project in that folder
				self.data=deepcopy(blankProject)
				self.setProject(self.data, fileName)
				
				self.log("Started a new blank project named '"+fileName+"'.")
				
				# Are we already in that folder?
				if folderName!=os.getcwd():
					# Go to folder
					os.chdir(folderName)
					
				# Log folder name
				self.logCwd()
			else:
				# Does not exist, start a new blank project in current folder
				self.log("Folder '"+folderName+"' does not exist.")
				self.newProject()
	
	def logCwd(self):
		self.log("Current folder is '"+os.getcwd()+"'.")
		
	@Slot()
	def save(self):
		# If active tab is postprocessing
		ndx=self.tabWidget.currentIndex()
		w=self.tabWidget.widget(ndx)
		if type(w) is QPResultsViewer:
			# Save postprocessing
			self.savePostprocessingFile(w)
		else:
			# Save project
			self.saveProject()
	
	@Slot()
	def saveAll(self):
		# Go through all tabs, save project and postprocessing tabs
		st=self.saveProject()
		# Go through all tabs, save postprocessing files
		for ndx in range(self.tabWidget.count()):
			w=self.tabWidget.widget(ndx)
			if type(w) is QPResultsViewer:
				# Save it
				st=st and self.savePostprocessingFile(w)
		
		return st
	
	@Slot()
	def saveAs(self):
		# Save As always saves the project
		return self.saveProjectAs()
	
	# Save the project, open file dialog if the project is unnamed
	def saveProject(self):
		if (self.projectFileName is None): 
			return self.saveProjectAs()
		else:
			return self.saveProjectFile(self.projectFileName)
	
	# Save postprocessing widget to file
	def savePostprocessingFile(self, ppWidget):
		if ppWidget.savePostprocessingFile():
			# Mark widget unmodified
			self.markWidgetUnmodified(ppWidget)
			return True
		else:
			return False
		
	# Open a file name dialog, then save project
	def saveProjectAs(self):
		dialog=QFileDialog(self)
		dialog.setWindowModality(Qt.WindowModality.WindowModal)
		dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
		dialog.setDirectory(os.getcwd())
		dialog.setNameFilters([
			"Project files (*.pog)", 
			"All files (*)"
		])
		if (dialog.exec() != QDialog.DialogCode.Accepted.value):
			return False
		
		txt=dialog.selectedFiles()[0]
		
		# Force extension *.pog
		l=txt.split(".")
		if len(l)<2 or l[-1]!="pog":
			txt+=".pog"
		
		return self.saveProjectFile(txt)
		
	# Save data in file 'name' regardless of the state of the project 
	def saveProjectFile(self, name):
		# Force commit the data in the project
		self.projectWidget.forceCommit()
		self.tasksWidget.forceCommit()
		
		try:
			p=os.path.expanduser(name)
			p=os.path.abspath(p)
			fpath, fname = os.path.split(p)
			
			dtxt=json.dumps(self.data, indent=2)
			with open(p, "w+") as f:
				f.write(dtxt)
			
			self.projectFileName=fname
			self.updateTitle()
			
			self.log("Saved project file '"+fname+"'.")
			
			# Set working folder
			if fpath!=os.getcwd():
				os.chdir(fpath)			
				# Display current folder message only if current folder is changed
				self.logCwd()
			
			# Project is no longer modified
			self.markProjectUnmodified()
			
			# Force poll in tasks monitor
			guiglobals.tasksMonitor.poll()
			self.updateTaskStatus()
			self.updateCPUstatus()
			self.enableTaskActions()
		
			return True
		except:
			self.log("Failed to save file '"+name+"'.", isError=True)
			return False
	
	def countUnsaved(self):
		count=0
		projectChanged=False
		for w in self.changedWidgets:
			if type(w) is QPResultsViewer:
				count+=1
			else:
				projectChanged=True
		
		return projectChanged, count
	
	def maybeSavePostprocessing(self, ppWidget):
		if ppWidget not in self.changedWidgets:
			return True
		
		title=self.tabTitle[ppWidget]
		
		ret=QMessageBox.warning(
			self, "Save changes?", 
			"The postprocessing settings have been modified.\n"+
			"Do you want to save postprocessing settings for '"+title+"'?", 
			QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel
		)
		if ret==QMessageBox.StandardButton.Save:
			return self.savePostprocessingFile(ppWidget)
		elif ret==QMessageBox.StandardButton.Cancel:
			return False
		else:
			return True
	
	def maybeSaveAll(self):
		# If nothing is modified, we're done
		if not self.isWindowModified():
			return True
		
		# Count unsaved items
		projectChanged, unsavedPostprocCount = self.countUnsaved()
		
		msg="The following items were modified but not saved:\n"
		if projectChanged:
			msg+="  project\n"
		if unsavedPostprocCount>0:
			msg+="  postprocessing setup for "+str(unsavedPostprocCount)+" result file(s)\n" 
		msg+="Do you want to save them?"
		ret=QMessageBox.warning(
			self, "Save changes?", msg, 
			QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel
		)
		if ret==QMessageBox.StandardButton.Save:
			return self.saveAll()
		elif ret==QMessageBox.StandardButton.Cancel:
			return False
		else:
			return True
	
		
	def updateTitle(self):
		displayName="Untitled" if self.projectFileName is None else self.projectFileName
		self.setWindowTitle(displayName+"[*] \u2014 PyOPUS GUI")
	
	@Slot()
	def openFile(self):
		dialog=QFileDialog(self)
		dialog.setWindowModality(Qt.WindowModality.WindowModal)
		dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
		dialog.setDirectory(os.getcwd())
		dialog.setNameFilters([
			"All PyOPUS GUI files (*.pog *.log *.sqlite)", 
			"Project files (*.pog)", 
			"Log files (*.log)", 
			"Result files (*.sqlite)", 
			"All files (*)"
		])
		if (dialog.exec() != QDialog.DialogCode.Accepted.value):
			return
		
		name=dialog.selectedFiles()[0]
		if len(name)>0:
			if name[-4:]==".pog":
				if self.maybeSaveAll():
					# Mark all widgets unmodified so we don't get another dialog
					self.markAllWidgetsUnmodified()
			
					self.loadFile(name)
			elif name[-4:]==".log":
				rp=os.path.realpath(name)
				self.logTab(rp)
			elif name[-7:]==".sqlite":
				rp=os.path.realpath(name)
				self.resultsTab(rp)
			else:
				fn=os.path.split(name)[-1]
				QMessageBox.information(self, "Cannot open file", "Don't know how to open '"+fn+"'.")
		
	# Load data from file 'name' regardless of the state of the project
	def loadFile(self, name, forceLogCWD=False):
		try:
			p=os.path.expanduser(name)
			p=os.path.abspath(p)
			fpath, fname = os.path.split(p)
			with open(p, "r") as f:
				jtxt=f.read()
			data=json.loads(jtxt)
		except:
			self.log("Failed to open file '"+name+"'.", isError=True)
			return False
		
		try:
			fv=data['info']['version']
		except:
			self.log("Bad file format. Keeping old project.", isError=True)
			return False
		
		# Convert if needed
		convMsg, convStatus = convertProject(data)
		
		# Conversion failed
		if convMsg!="OK":
			self.log(f"Failed to convert '{name}': {convMsg}", isError=True)
			return False
		
		# Add missing fields
		projectFixer(data)
		
		# Set working folder
		if fpath!=os.getcwd() or forceLogCWD:
			os.chdir(fpath)
			
		self.setProject(data, fname)
		
		# Conversion took place
		if convStatus:
			self.log(f"Project '{name}' was converted from an older format.")
			self.log("* After saving it will become incompatible with older versions of the GUI.")
			
			# self.markProjectModified()
		
		self.log("Loaded project '"+fname+"' successfully.")
		
		# Display current folder always after open
		self.logCwd()
		
		return True
		
	def closeEvent(self, e):
		# Save GUI config to current folder
		self.writeGUIConfig()
		
		if self.maybeSaveAll():
			# Mark all widgets unmodified so we don't get another dialog
			self.markAllWidgetsUnmodified()
			# Cleanup
			self.closeAllTabs()
			self.projectWidget.destroy()
			self.tasksWidget.destroy()
			e.accept()
		else:
			e.ignore()
		
	@Slot()
	def about(self):
		QMessageBox.information(
			self, "About PyOPUS GUI",
			"<p>This is <b>PyOPUS GUI</b></p>"
			"<p>Version "+libVersion+"</p>"+
			"<p>(c)2017 EDA Lab FE Uni-LJ</p>"
		);
	
	def log(self, txt, isError=False, asHtml=True):
		self.loggerWidget.log(txt, isError, asHtml)

def diagnoseSimulators():
	from ..simulator import simulatorClass
	from .values import simulators

	txt=""
	found=False
	for name, key in simulators:
		cls=simulatorClass(key)
		simPath=cls.findSimulator()
		if simPath is not None:
			txt+="Found local simulator "+name+": "+simPath+"\n"
			found=True
	if not found:
		txt+="No local simulator found.\n"
	
	return txt

def diagnoseVM():
	from ..parallel import base
	from . import guiglobals
	
	if not guiglobals.mpiSupported:
		txt="MPI launcher not found.\nMPI is not supported on this computer.\n"
	else:
		txt="Found MPI launcher: "+guiglobals.mpiLauncher+"\n"
	
		txt+="Machine's VM mirrored storage:\n"
		ii=1
		for name in base.ParallelMirroredStorage:
			txt += f"-- {ii}: {name}\n"
			ii+=1
		txt+="Machine's VM local storage: "+base.ParallelLocalStorage+"\n"
	
	return txt

mainWindow=None

def main():
	import sys
	import platform
	from . import resources
	global mainWindow

	appName="pyog"
	
	if platform.platform().startswith('Windows'):
		import ctypes
		myappid = 'feunilj.pyopus.gui.1' # arbitrary string
		ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

	def argError(msg):
		sys.stderr.write(msg+"\n")
		sys.stderr.flush()
		sys.exit(1)

	# Parse command line before the GUI is created so that help and
	# errors do not need a display. Tabs are opened in the order given
	# by the command line, the last one is active.
	projectName=None
	actions=[]
	needProject=False
	taskActions=[]
	overwrite=False
	force=False
	timeout=10000
	waitTimeout=None
	# Task of the last --start, --start-parallel, --log, or --results
	activeTask=None
	ndx=1
	while ndx<len(sys.argv):
		arg=sys.argv[ndx]
		if arg=="-h" or arg=="--help":
			print("PyOPUS GUI usage:")
			print("  "+appName+" [options] [project_file.pog] [log_file.log] [results_file.sqlite] ...")
			print("")
			print("  Open files")
			print("    project_file.pog      open project (at most one)")
			print("    log_file.log          open log file in a tab")
			print("    results_file.sqlite   open results database in a tab")
			print("")
			print("  Options (require a project file)")
			print("    --log TASK       open the log of design task TASK in a tab")
			print("    --results TASK   open the results of design task TASK in a tab")
			print("    --tasks          activate the design tasks tab")
			print("")
			print("  Other options")
			print("    --hosts          open the MPI hosts tab")
			print("    --project        activate the project tab")
			print("")
			print("  Tabs are opened in the order given, the last one is active.")
			print("")
			print("  Task actions (require a project file, performed without the GUI)")
			print("    --clear TASK            delete results of TASK (folder TASK and TASK.sqlite)")
			print("    --start TASK            start TASK, wait until it is running")
			print("    --start-parallel TASK   start TASK in MPI mode, wait until it is running")
			print("    --stop TASK             stop TASK, wait until it is stopped")
			print("    --unlock TASK           delete the lock files of a lost TASK or a TASK")
			print("                            with inconsistent lock files")
			print("    --wait TASK             wait until TASK is finished, error if it")
			print("                            finished with exit status other than 0 or")
			print("                            is lost")
			print("    --finished TASK         exit code 0 if TASK is finished, 1 if not")
			print("    --status TASK           exit code 0 if TASK is starting, running, or")
			print("                            finished with exit status 0, 2 if it finished")
			print("                            with exit status other than 0, 3 if it is")
			print("                            stopping, 4 if it is lost, 1 otherwise")
			print("    --overwrite             allow --start/--start-parallel to delete")
			print("                            existing results (any position)")
			print("    --force                 allow --unlock in any state (any position)")
			print("    --timeout MS            how long --start, --start-parallel, --stop, and")
			print("                            --unlock wait (default 10000), applies to the")
			print("                            actions that follow it")
			print("    --wait-timeout S        how long --wait waits in seconds (default and")
			print("                            'forever' mean no limit), applies to the")
			print("                            actions that follow it")
			print("")
			print("  Actions are performed in the order given. The first error aborts the")
			print("  sequence with exit code 1. --finished and --status end the sequence")
			print("  with their own exit code. After the actions the GUI is opened only if")
			print("  tab options (--log, --results, --hosts, --tasks, --project) or .log/.sqlite")
			print("  files are given. The task of the last --start, --start-parallel, --log, or")
			print("  --results becomes the active task in the GUI. ")
			print("")
			print("  A task is lost if its launcher process is gone while the task is")
			print("  starting, running, or stopping (detected at once on the same host,")
			print("  otherwise when its heartbeat file is older than 60 s).")
			print("")
			print("  Help")
			print("    "+appName+" [-h|--help]")
			print("")
			sys.exit(0)
		elif arg=="--log" or arg=="--results":
			if ndx+1>=len(sys.argv):
				argError(f"Option {arg} needs a task name.")
			actions.append([ "tasklog" if arg=="--log" else "taskresults", sys.argv[ndx+1] ])
			activeTask=sys.argv[ndx+1]
			needProject=True
			ndx+=1
		elif arg=="--tasks":
			actions.append([ "taskstab", None ])
			needProject=True
		elif arg=="--hosts":
			# Hosts list is not a part of the project
			actions.append([ "hoststab", None ])
		elif arg=="--project":
			actions.append([ "projecttab", None ])
		elif arg in [ "--clear", "--start", "--start-parallel", "--stop", "--unlock", "--wait", "--finished", "--status" ]:
			if ndx+1>=len(sys.argv):
				argError(f"Option {arg} needs a task name.")
			# Timeouts given so far apply to this action
			taskActions.append([ arg[2:], sys.argv[ndx+1], timeout, waitTimeout ])
			if arg in [ "--start", "--start-parallel" ]:
				activeTask=sys.argv[ndx+1]
			ndx+=1
		elif arg=="--overwrite":
			overwrite=True
		elif arg=="--force":
			force=True
		elif arg=="--timeout":
			try:
				timeout=int(sys.argv[ndx+1])
				if timeout<=0:
					raise ValueError()
			except (IndexError, ValueError):
				argError("Option --timeout needs a positive integer (milliseconds).")
			ndx+=1
		elif arg=="--wait-timeout":
			try:
				if sys.argv[ndx+1]=="forever":
					waitTimeout=None
				else:
					waitTimeout=float(sys.argv[ndx+1])
					if not waitTimeout>0:
						raise ValueError()
			except (IndexError, ValueError):
				argError("Option --wait-timeout needs a positive number (seconds) or 'forever'.")
			ndx+=1
		elif arg.startswith("-"):
			argError(f"Unknown option '{arg}'. Use -h for help.")
		elif arg.rfind(".pog")>=0:
			if projectName is not None:
				argError("Multiple project (.pog) files specified.")
			projectName=os.path.realpath(arg)
		elif arg.rfind(".log")>=0:
			actions.append([ "log", os.path.realpath(arg) ])
		elif arg.rfind(".sqlite")>=0:
			actions.append([ "results", os.path.realpath(arg) ])
		else:
			argError("Unknown file type, file '"+arg+"'.")
		ndx+=1

	if needProject and projectName is None:
		argError("Options --log, --results, and --tasks require a project (.pog) file.")

	# Task actions are performed without the GUI
	if len(taskActions)>0:
		if projectName is None:
			argError("Task actions require a project (.pog) file.")
		try:
			code=runActions(projectName, taskActions, overwrite, force)
		except KeyboardInterrupt:
			# Started tasks are detached and keep running
			sys.stderr.write("Interrupted.\n")
			sys.stderr.flush()
			sys.exit(1)

		# Status queries and errors end the sequence,
		# without tab options there is nothing more to do
		queried=any(a[0] in [ "finished", "status" ] for a in taskActions)
		if code!=0 or queried or len(actions)==0:
			sys.exit(code)

	app = QApplication(sys.argv)
	# Use the same compact style on all platforms, unless the user chose one
	if not os.environ.get("QT_STYLE_OVERRIDE"):
		app.setStyle("Fusion")

	w=QPMainWindow()
	mainWindow=w
	icon=QIcon()
	icon.addFile(":resources/gui.png")
	icon.addFile(":resources/gui24.png")
	icon.addFile(":resources/gui32.png")
	icon.addFile(":resources/gui48.png")
	icon.addFile(":resources/gui256.png")
	w.setWindowIcon(icon)
	
	w.log("Running diagnostic tests on local machine.")
	w.log(f"Hostname '{guiglobals.hostname}', {guiglobals.localCPUcount} CPU(s).")
	w.log(diagnoseSimulators())
	w.log(diagnoseVM())
	w.log("Local machine diagnostic tests finished.")
	w.log(f"Using PyOPUS GUI file format version {version}.")
	
	# Load project
	if projectName is not None:
		if not w.loadFile(projectName, True):
			# On failure try to start a new blank project with given name
			w.newNamedProject(projectName)
	else:
		# Start unnamed blank project in current folder
		w.newProject()

	# Open tabs in the order given on the command line
	for action, arg in actions:
		if action=="log":
			w.logTab(arg)
		elif action=="results":
			w.resultsTab(arg)
		elif action=="taskstab":
			w.viewTasks()
		elif action=="hoststab":
			w.viewHosts()
		elif action=="projecttab":
			w.viewProject()
		elif w.findTaskByName(arg) is None:
			msg=f"Design task '{arg}' not found in project."
			w.log(msg, isError=True)
			sys.stderr.write(msg+"\n")
			sys.stderr.flush()
		elif action=="tasklog":
			w.viewTaskLog(arg)
		elif action=="taskresults":
			w.viewTaskResults(arg)

	# Task of the last --start, --start-parallel, --log, or --results becomes the active task
	if activeTask is not None:
		w.selectTask(activeTask)

	w.log("Welcome to PyOPUS GUI.")
	
	w.show()
	app.exec()
	
	return 0

if __name__=='__main__':
	# Run main() from the imported module, not from __main__, so that
	# other modules importing mainwindow see the same mainWindow.
	# Prefer python3 -m pyopus.gui
	import sys
	from pyopus.gui.mainwindow import main as _main
	sys.exit(_main())
	
