export const timePretty = (isoString) => {
    const date = new Date(isoString)
    const now = new Date();
    const yesterday = new Date();
    yesterday.setDate(now.getDate() -1);

    const time = date.toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit"});
    const day = date.toLocaleDateString("en-US");

    if (day === now.toLocaleDateString()){
        return `Today at ${time}`
    } else if (day === yesterday.toLocaleDateString()) {
        return `Yesterday at ${time}`
    }

    
    return `${day} at ${time}`;
}