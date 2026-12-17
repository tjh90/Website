package website.blackboard.pen;

import org.teavm.jso.dom.events.Event;
import org.teavm.jso.dom.xml.Element;

/**
 * Follows the mouse, finger or stylus on the Blackboard.
 *
 * <p>Draws a line and sends it to the site, which decides whether to keep it. The page gives this
 * its layer of the board only while the Draw tool is chosen.
 */
public final class Pen {
    private static final int MIN_STEP = 3;
    private static final int MAX_POINTS = 500;
    private static final int NO_POINTER = -1;

    private final StrokeQueue queue = new StrokeQueue();

    private int pointerId = NO_POINTER;

    private Element line;
    private String colour = "";
    private StringBuilder points = new StringBuilder();
    private int count;
    private Board.Point last;

    private Pen() {}

    /**
     * Starts listening. Runs once for each full page load.
     *
     * @param arguments unused
     */
    public static void main(String[] arguments) {
        var pen = new Pen();
        var document = Board.document();
        document.addEventListener("pointerdown", pen::press);
        document.addEventListener("pointermove", pen::move);
        document.addEventListener("pointerup", pen::release);
        document.addEventListener("pointercancel", pen::release);
        document.getDocumentElement().setAttribute("data-pen", "ready");
    }

    private void press(Event event) {
        var pointer = (PointerEvent) event;
        var layer = Board.penLayer();
        if (layer == null || event.getTarget() != layer) {
            return;
        }
        if (!pointer.isPrimary() || pointer.getButton() != 0) {
            return;
        }
        finish();
        pointerId = pointer.getPointerId();
        ((CapturingElement) (Object) layer).setPointerCapture(pointerId);
        colour = Board.colour();
        points = new StringBuilder();
        count = 0;
        last = null;
        line = Board.createLine(colour);
        layer.appendChild(line);
        draw(pointer);
    }

    private void move(Event event) {
        var pointer = (PointerEvent) event;
        if (pointer.getPointerId() != pointerId) {
            return;
        }

        // Firefox does not report a release outside its window, only movement with nothing pressed.
        if (pointer.getButtons() == 0) {
            finish();
        } else {
            draw(pointer);
        }
    }

    private void release(Event event) {
        if (((PointerEvent) event).getPointerId() == pointerId) {
            finish();
        }
    }

    private void draw(PointerEvent pointer) {
        var point = Board.locate(pointer);
        if (point == null) {
            finish();
            return;
        }
        if (last != null
                && Math.abs(point.x() - last.x()) < MIN_STEP
                && Math.abs(point.y() - last.y()) < MIN_STEP) {
            return;
        }
        if (count > 0) {
            points.append(' ');
        }
        points.append(point.x()).append(',').append(point.y());
        count++;
        last = point;

        // A line needs two points to be visible; repeating the first shows a dot.
        line.setAttribute("points", count == 1 ? points + " " + points : points.toString());
        if (count == MAX_POINTS) {
            finish();
        }
    }

    private void finish() {
        pointerId = NO_POINTER;
        if (line != null) {
            queue.add(line, points.toString(), colour);
            line = null;
        }
    }
}
