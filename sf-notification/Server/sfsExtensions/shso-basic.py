# shso basic
#
# import mysql.connector
import time

def init():
	global db 
	global cmdMap

	cmdMap = {"ping": handlePing, "keepAlive": handleKeepAlive }
	
	db = _server.getDatabaseManager()


def destroy():
	_server.trace( "Python extension dying" )


def escapeQuotes(value):
	return str(value).replace("\\", "\\\\").replace("'", "''")


def handleRequest(cmd, params, who, roomId, protocol):
	#if protocol == "xml":
	if cmdMap.has_key(cmd):
		cmdMap[cmd](params, who, roomId)
		

def handleInternalEvent(evt):
	if evt.getEventName() != "loginRequest":
		return

	chan = evt.getObject("chan")
	nick_parts = str(evt.getParam("nick")).split(",")
	if len(nick_parts) < 2:
		sendLoginError(chan, "Wrong client, use launcher to check for updates")
		return
	if nick_parts[1].split(".")[0] != "18":
		sendLoginError(chan, "Invalid client version")
		return

	nick = escapeQuotes(nick_parts[0])
	password_hash = escapeQuotes(evt.getParam("pass"))
	key = escapeQuotes(_server.getSecretKey(chan))
	query = ("SELECT Username, Nick, ID, Paid, Password FROM user "
		"WHERE Username = '%s' AND MD5(CONCAT('%s', Password)) = '%s'") % (nick, key, password_hash)
	users = db.executeQuery(query)
	if not users or users.size() != 1:
		sendLoginError(chan, "Invalid credentials, check your username and password")
		return

	row = users.get(0)
	username = row.getItem("Username")
	player_id = row.getItem("ID")
	_server.loginUser(row.getItem("Nick") or username, row.getItem("Password"), chan)
	user = _server.getUserByChannel(chan)
	if user is None:
		sendLoginError(chan, "Could not start a login session")
		return

	tokens = db.executeQuery("SELECT UUID() AS token")
	if not tokens or tokens.size() != 1:
		sendLoginError(chan, "Could not create a session token")
		_server.disconnectUser(user)
		return
	session_token = tokens.get(0).getItem("token")
	save_token = ("INSERT INTO tokens (userID, token) VALUES (%d, '%s') "
		"ON DUPLICATE KEY UPDATE token = '%s'") % (int(player_id), session_token, session_token)
	if not db.executeCommand(save_token):
		sendLoginError(chan, "Could not save the session token")
		_server.disconnectUser(user)
		return

	db.executeCommand("UPDATE user SET LastLogin = CURRENT_TIMESTAMP WHERE ID = %d" % int(player_id))
	response = {"_cmd": "logOK", "name": username, "id": str(user.getUserId()),
		"playerId": player_id, "paid": row.getItem("Paid"), "sessionToken": session_token}
	_server.sendResponse(response, -1, None, chan)
	_server.sendRoomList(user)
	lobby = _server.getCurrentZone().getRoomByName("lobby")
	_server.joinRoom(user, -1, True, lobby.getId(), "", False, True)
	_server.sendResponse({"_cmd": "notification_ready"}, -1, None, [user])


def sendLoginError(chan, message):
	_server.sendResponse({"_cmd": "logKO", "err": message, "status": 403}, -1, None, chan)


def handlePing(params, who, roomId):
	response = {}
	response["_cmd"] = "ping"

	_server.sendResponse(response, -1, None, [who])
	
def handleKeepAlive(params, who, roomId):
	response = {}
	response["_cmd"] = "keepAlive"

	_server.sendResponse(response, -1, None, [who])
