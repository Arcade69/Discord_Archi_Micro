import { apiFetch } from "./api";

export const getMessages = (channelId, cursor) => {
    const searchParams = new URLSearchParams();

    if (cursor){
        searchParams.set('cursor', cursor);
    }

    const query = searchParams.toString()
    const suffix = query ? `?${query}` : "";
    return apiFetch(`/channels/${channelId}/messages${suffix}` );
}

export const sendMessage = (channelId, content, idempotencyKey) => {

    return apiFetch(`/channels/${channelId}/messages`, {
        method: "POST", 
        body: {content},
        headers: {"idempotency-key": idempotencyKey},
    });
}


