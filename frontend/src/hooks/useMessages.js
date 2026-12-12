import { useEffect, useState, useCallback } from "react";
import { getMessages } from "../services/messages";

export function useMessages(channelId){
    const [messages, setMessage] = useState([]);
    const [nextCursor, setNextCursor] = useState(null);
    const [messagesLoading, setMessagesLoading] = useState(true);
    const [error, setError] = useState("");
    const [loadingOlder, setLoadingOlder] =useState(false);

    const loadOlder = useCallback(async () => {
            if(!nextCursor || loadingOlder) return;
            
            setLoadingOlder(true);
            try{
                const data = await getMessages(channelId, nextCursor);
                setMessage((prev) => [...data.messages.toReversed(), ...prev]);
                setNextCursor(data.next_cursor);
            } catch (err ){
                setError(err.message);
            }finally{
                setLoadingOlder(false);
            }
    }, [channelId, nextCursor, loadingOlder])
    

    useEffect(() =>{
        if (!channelId) return undefined;
        let ignore = false;
        
        const fetchMessage = async () => {

            try {
                const data = await getMessages(channelId);
                if(!ignore){
                    const oldestFirst = data.messages.toReversed();
                    setMessage(oldestFirst);
                    setNextCursor(data.next_cursor);
                }
            } catch (err){
                if (!ignore) setError(err.message);
            } finally{
                if (!ignore) setMessagesLoading(false);
            } 
        };

        fetchMessage();
        
        return() => {
            ignore = true;
        }
    }, [channelId]);

    return { messages, messagesLoading, error, nextCursor, loadOlder, loadingOlder};
}