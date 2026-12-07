export const validateUsername = (username) => {
  if (username.length < 2 || username.length > 32) {
    return "Username must have between 2 and 32 characters.";
  }
  return null; 
};

export const validatePasswords = (password, confirmPassword) => {
  if (password.length < 6) {
    return "Password must be at least 6 characters.";
  }
  if (password !== confirmPassword) {
    return "Passwords do not match.";
  }
  return null;
};