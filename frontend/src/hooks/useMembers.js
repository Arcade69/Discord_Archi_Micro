import { useEffect, useState, useCallback } from "react";
import { getMembers, getPresence } from "../services/api";

export function useMembers(serverId){
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);
    const [onlineIds, setOnlineIds] = useState([]);
    const [members, setMembers] = useState([]);
    
    const setOnline = useCallback((userId, isOnline) => {
        setOnlineIds((prev) => {
            if(isOnline){
                return (prev.includes(userId)) ? prev : [...prev, userId];
            }
            return prev.filter((id) => id !== userId);
        });
    }, []);
        
    useEffect(() => {
        if (!serverId) return undefined;
        let ignore = false;
        let ids = [];

        const refreshPresence = async () =>{
            if (ids.length === 0) return undefined;
            try {
                const data = await getPresence(ids);
                if (!ignore){
                    setOnlineIds(data.online);
                } 
            } catch {
                // échec ignoré 
            }
        };

        const load = async () => {
            try {
                const list = await getMembers(serverId);
                ids = list.map((m) => m.id);
                if (!ignore){
                    setMembers(list);
                }
                await refreshPresence();
                
            } catch (err){
                if (!ignore) setError(err.message);
            } finally{
                if (!ignore) setLoading(false);
            }
        };

        load();
        const timer = setInterval(refreshPresence, 30_000);        

        return() => {
            ignore = true;
            clearInterval(timer);
        };

    }, [serverId]);
    return {members, onlineIds, loading, error, setOnline};
}