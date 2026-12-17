package website.blackboard.pen;

import org.teavm.jso.browser.Window;
import org.teavm.jso.dom.events.Event;
import org.teavm.jso.dom.html.HTMLDocument;
import org.teavm.jso.dom.html.HTMLInputElement;
import org.teavm.jso.dom.xml.Element;

/**
 * The parts of the page that the module uses.
 *
 * <p>Elements are looked up each time, because in-place navigation and live updates replace them.
 */
final class Board {
    static final int WIDTH = 1200;
    static final int HEIGHT = 900;

    private static final String SVG = "http://www.w3.org/2000/svg";

    private Board() {}

    /**
     * A position on the board.
     *
     * @param x distance from the left, in board units
     * @param y distance from the top, in board units
     */
    record Point(int x, int y) {}

    static HTMLDocument document() {
        return Window.current().getDocument();
    }

    /**
     * Finds the layer that receives gestures.
     *
     * @return the layer, or {@code null} if the page does not show an editable board
     */
    static Element penLayer() {
        return document().getElementById("pen-layer");
    }

    /**
     * Creates a line in a palette colour, not yet on the page.
     *
     * @param colour the palette name
     * @return the line
     */
    static Element createLine(String colour) {
        Element line = document().createElementNS(SVG, "polyline");
        line.setAttribute("class", "ink-" + colour);
        return line;
    }

    /**
     * Finds where on the board a pointer is.
     *
     * @param event the pointer event
     * @return the nearest position on the board, or {@code null} if the board is not on the page
     */
    static Point locate(PointerEvent event) {
        var layer = document().getElementById("pen-layer");
        if (layer == null) {
            return null;
        }
        var box = layer.getBoundingClientRect();
        double x = (event.getClientX() - box.getLeft()) * (double) WIDTH / box.getWidth();
        double y = (event.getClientY() - box.getTop()) * (double) HEIGHT / box.getHeight();
        return new Point(Math.clamp(Math.round(x), 0, WIDTH), Math.clamp(Math.round(y), 0, HEIGHT));
    }

    /**
     * Reads the chosen colour.
     *
     * @return the palette name
     */
    static String colour() {
        var chosen = document().querySelector("#tools input[name=colour]:checked");
        return chosen == null ? "white" : ((HTMLInputElement) chosen).getValue();
    }

    /**
     * Shows a message in the status line.
     *
     * @param message the message
     */
    static void say(String message) {
        var status = document().getElementById("board-status");
        if (status != null) {
            status.setTextContent(message);
        }
    }

    /** Asks for the site's version of the board now, instead of at the next live update. */
    static void refresh() {
        var poller = document().getElementById("board-poller");
        if (poller != null) {
            poller.dispatchEvent((Event) (Object) new NamedEvent("refresh"));
        }
    }
}
