import { useOutletContext } from "react-router-dom";

const Home = () => {
  const { me, error, openProfile } = useOutletContext();

  return (
    <div>
      {me && (
        <>
          <h1>Bienvenue {me.username} !</h1>
        </>
      )}
      <p>Choisis un serveur à gauche.</p>
      {error && <p>{error}</p>}
      {!error && !me && <p>Loading...</p>}
    </div>
  );
};

export default Home;