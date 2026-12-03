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
	nick = escapeQuotes(str(evt.getParam("nick")).split(",")[0])
	password_hash = escapeQuotes(evt.getParam("pass"))
	key = escapeQuotes(_server.getSecretKey(chan))
	query = ("SELECT Username, Nick, ID, Password FROM user "
		"WHERE Username = '%s' AND MD5(CONCAT('%s', Password)) = '%s'") % (nick, key, password_hash)
	users = db.executeQuery(query)
	if not users or users.size() != 1:
		sendLoginError(chan, "Invalid credentials, check your username and password")
		return

	row = users.get(0)
	username = row.getItem("Username")
	player_id = row.getItem("ID")
	token_query = "SELECT token FROM tokens WHERE userID = %d" % int(player_id)
	tokens = db.executeQuery(token_query)
	if not tokens or tokens.size() != 1 or tokens.get(0).getItem("token") is None:
		save_token = ("INSERT INTO tokens (userID, token) VALUES (%d, UUID()) "
			"ON DUPLICATE KEY UPDATE token = COALESCE(token, UUID())") % int(player_id)
		if db.executeCommand(save_token):
			tokens = db.executeQuery(token_query)
	if not tokens or tokens.size() != 1 or tokens.get(0).getItem("token") is None:
		sendLoginError(chan, "Could not load the session token")
		return

	_server.loginUser(row.getItem("Nick") or username, row.getItem("Password"), chan)
	user = _server.getUserByChannel(chan)
	if user is None:
		sendLoginError(chan, "Could not start a login session")
		return

	_server.setUserVariables(user, {"Ready": "False"}, True)
	response = {"_cmd": "logOK", "name": username, "id": str(user.getUserId()),
		"playerId": player_id, "sessionToken": tokens.get(0).getItem("token")}
	_server.sendResponse(response, -1, None, chan)
	_server.sendRoomList(user)
	lobby = _server.getCurrentZone().getRoomByName("lobby")
	_server.joinRoom(user, -1, True, lobby.getId(), "", False, True)
	_server.sendResponse({"_cmd": "notification_ready"}, -1, None, [user])


def sendLoginError(chan, message):
	_server.sendResponse({"_cmd": "logKO", "err": message, "status": 403}, -1, None, chan)


def handlePing(params, who, roomId):
	#_server.trace("params[0]=" + params[0])
	cliTime = params[0]         # in milisec
	srvTime = str(int(round(time.time() ))) # in sec....convert to millisec at client
	# _server.trace("srvTime=" + srvTime)
	#response = "ping%-%" + cliTime + "%" + srvTime
	#response = {}
	#response["_cmd"] = "ping"
	#response["val1"] = "-"
	#response["val2"] = cliTime
	#response["val3"] = srvTime
	
	response = []
	response.append("ping")
	response.append(cliTime)	
	response.append(srvTime)
	
	#response.append("ping")
	#response.append({"val":cliTime}) 
	#response.append({"val":srvTime})

	_server.sendResponse(response, -1, None, [who], _server.PROTOCOL_STR)

	
def handleKeepAlive(params, who, roomId):
	response = {}
	response["_cmd"] = "keepAlive"

	_server.sendResponse(response, -1, None, [who])
