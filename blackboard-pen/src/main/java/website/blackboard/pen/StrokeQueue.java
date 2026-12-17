package website.blackboard.pen;

import java.util.ArrayDeque;
import java.util.Deque;
import org.teavm.jso.ajax.XMLHttpRequest;
import org.teavm.jso.dom.xml.Element;

/**
 * Sends finished strokes to the site, one at a time so that they keep their order.
 *
 * <p>A stroke that could not be saved stays on the page, marked, and is sent again with the next
 * one.
 */
final class StrokeQueue {
    private static final int CREATED = 201;
    private static final int UNPROCESSABLE = 422;

    private final Deque<Stroke> waiting = new ArrayDeque<>();
    private boolean sending;
    private boolean failed;

    /**
     * A finished stroke.
     *
     * @param line the line shown while the stroke is not saved
     * @param points the path, as {@code x,y} pairs separated by spaces
     * @param colour the palette name
     */
    private record Stroke(Element line, String points, String colour) {}

    /**
     * Adds a finished stroke and starts sending.
     *
     * @param line the line on the page
     * @param points the path, as {@code x,y} pairs separated by spaces
     * @param colour the palette name
     */
    void add(Element line, String points, String colour) {
        waiting.add(new Stroke(line, points, colour));
        sendNext();
    }

    private void sendNext() {
        if (sending || waiting.isEmpty()) {
            return;
        }
        sending = true;
        Stroke stroke = waiting.peek();
        var request = new XMLHttpRequest();
        request.open("POST", "/blackboard/strokes");
        request.setRequestHeader("Content-Type", "application/x-www-form-urlencoded");
        request.onComplete(() -> finish(stroke, request.getStatus(), request.getResponseText()));

        // Form encoding: a space is written as a plus sign. Nothing else here needs escaping.
        request.send("colour=" + stroke.colour() + "&points=" + stroke.points().replace(' ', '+'));
    }

    private void finish(Stroke stroke, int status, String response) {
        sending = false;
        switch (status) {
            case CREATED -> {
                waiting.remove();
                show(stroke, response);
                if (waiting.isEmpty()) {
                    Board.refresh();
                    if (failed) {
                        failed = false;
                        Board.say("Your drawing is saved.");
                    }
                }
                sendNext();
            }
            case UNPROCESSABLE -> {
                // Sending it again cannot succeed.
                waiting.remove();
                stroke.line().delete();
                Board.say(response);
                sendNext();
            }
            default -> {
                failed = true;
                for (Stroke unsaved : waiting) {
                    unsaved.line().setAttribute("class", "not-saved ink-" + unsaved.colour());
                }

                // Status 0 means that there was no answer; a server failure may answer with a page.
                boolean explained = status >= 400 && status < 500;
                Board.say(
                        explained
                                ? response
                                : "Couldn't reach the site. Your drawing isn't saved.");
            }
        }
    }

    /** Puts a saved line among the items until the site's version of it arrives. */
    private static void show(Stroke stroke, String id) {
        stroke.line().delete();
        var items = Board.document().getElementById("board-items");

        // The next update may have won the race, or the person may have left the page.
        if (items != null && Board.document().getElementById("item-" + id) == null) {
            stroke.line().setAttribute("id", "item-" + id);
            stroke.line().setAttribute("class", "item ink-" + stroke.colour());
            items.appendChild(stroke.line());
        }
    }
}
