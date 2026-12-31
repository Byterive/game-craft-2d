using UnityEngine;
using UnityEngine.UIElements;

// label.text = "commented out";
/* scoreText.text = "block comment"; */
public class Hud : MonoBehaviour
{
    public TMPro.TMP_Text title;

    void Start()
    {
        title.text = "Welcome back";
        title.text = won ? "You win!" : "Try again";
        scoreLabel.text = "Score: " + score;
        nameLabel.text = PlayerPrefs.GetString("player_name");
        hint.text = string.Format("Press {0} to jump", key);
        hint.text = $"Level {level} of {total}";
        tmp.SetText("Lives: {0}", lives);
        Debug.Log("title.text = \"not ui\"");
        if (title.text == "Welcome back") { }
        var l = new Label("Options") { text = "Options menu" };
        path.text = @"C:\saves ""quoted""";
        GUILayout.Label("Debug FPS");
        title.text = "   ";
        title.text = "42";
        throw new System.Exception("Boom: " + x);
    }
}
