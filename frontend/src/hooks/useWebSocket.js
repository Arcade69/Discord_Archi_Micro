import { useEffect, useState, useCallback, useRef } from "react";import { getToken } from "../services/auth/firebase-login";
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
// en prod, ws devient automatiquement wss
const WS_URL = `${API_URL.replace(/^http/, "ws")}/ws`;

const PING_INTERVAL = 25_000;
const RETRY_BASE = 1_000;
const RETRY_MAX = 30_000;
const NO_RETRY_CODES=new Set([4401,4403])

export function useWebSocket({ enabled = true, onMessage } = {}){

  const [status, setStatus] = useState("connecting");

  const socketRef = useRef(null);
  const channelsRef = useRef(new Set());
  const onMessageRef = useRef(onMessage);
  const lastEventIdRef = useRef(null);
  const [reconnectCount, setReconnectCount] = useState(0);

  useEffect(()=> {
    onMessageRef.current = onMessage;
  }, [onMessage]);

  const subscribe = useCallback((channelId) => {
    if (!channelId) return;
    channelsRef.current.add(channelId);

    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "subscribe", channel_id: channelId }));
    }
  }, []);

  const sendTyping = useCallback((channelId) =>{
    if (!channelId) return;

    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "typing", channel_id: channelId }));
    }


  }, []);

  useEffect(() => {
    if (!enabled) return undefined;

    let socket = null;
    let pingTimer = null;
    let stopped = false;
    let retryTimer = null;
    let attempt = 0;

    const scheduleRetry = () => {
      if (stopped) return;
      const delay = Math.min(RETRY_BASE * 2 ** attempt, RETRY_MAX);
      attempt += 1;
      retryTimer = setTimeout(connect, delay);
    };

    const connect = async () => {
      let token;
      try {
        token = await getToken();
      } catch (err) {
        scheduleRetry();
        return;
      }

      if (stopped){
        return;
       } else if (!token){
        setStatus("closed");
        return;
      } 
      socket = new WebSocket(WS_URL);

      socket.onopen = () => {
        socket.send(JSON.stringify({ type: "auth", token }));
      };

      socket.onmessage = (event) => {
        let msg;
        try {
          msg = JSON.parse(event.data);
          if (msg.id){
            lastEventIdRef.current = msg.id;
          }
        } catch {
          return;
        }

        if (msg.type === "authenticated") {
          setStatus("open");
          socketRef.current = socket;
          
          channelsRef.current.forEach((channelId) => {
            socket.send(JSON.stringify({ type: "subscribe", channel_id: channelId }));
          });

          if(lastEventIdRef.current){
            socket.send(JSON.stringify({type: "resume", last_id: lastEventIdRef.current}));
          }

          if (attempt > 0){
            setReconnectCount((c) => c +1);
          }
          
          attempt = 0;
          clearInterval(pingTimer);

          pingTimer = setInterval(() => {
            if (socket.readyState === WebSocket.OPEN) {
              socket.send(JSON.stringify({ type: "ping" }));
            }
          }, PING_INTERVAL);
        } else if (msg.type === "resume_failed"){
          setReconnectCount((c) => c + 1);
        } else if (msg.type !== "pong") {
          onMessageRef.current?.(msg)
        }
      };

      socket.onclose = (event) => {
        clearInterval(pingTimer);
        if (socketRef.current === socket){
          socketRef.current = null;
        } 

        if (stopped) return;
        if (NO_RETRY_CODES.has(event.code)){
          setStatus("closed");
          return
        }
        setStatus("reconnecting");
        scheduleRetry();
      };

      socket.onerror = (error) => {
      };
    };

    connect();

    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      clearInterval(pingTimer);
      socketRef.current = null;
      socket?.close();
    };
  }, [enabled]);

  return { status: enabled ? status : "closed", subscribe, sendTyping, reconnectCount };

}