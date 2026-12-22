package website.blackboard.pen;

/**
 * Starts everything that needs a pointer.
 *
 * <p>One module serves every page that needs one, because it runs only once for each full page
 * load, while in-place navigation can go on to another of those pages.
 */
public final class Main {
    private Main() {}

    /**
     * Starts listening.
     *
     * @param arguments unused
     */
    public static void main(String[] arguments) {
        new Pen().listen();
        new Crop().listen();
        Board.document().getDocumentElement().setAttribute("data-pen", "ready");
    }
}
