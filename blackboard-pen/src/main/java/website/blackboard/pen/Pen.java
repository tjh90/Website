package website.blackboard.pen;

import org.teavm.jso.dom.xml.Element;

/**
 * Draws on the Blackboard.
 *
 * <p>Draws a line and sends it to the site, which decides whether to keep it. The page gives this
 * its layer of the board only while the Draw tool is chosen.
 */
final class Pen implements Drag.Handler {
    private static final int MIN_STEP = 3;
    private static final int MAX_POINTS = 500;

    private final StrokeQueue queue = new StrokeQueue();
    private final Drag drag = new Drag(this);

    private Element line;
    private String colour = "";
    private StringBuilder points = new StringBuilder();
    private int count;
    private Board.Point last;

    /** Starts listening. */
    void listen() {
        drag.listen();
    }

    @Override
    public boolean accepts(Element target) {
        return target == Board.penLayer();
    }

    @Override
    public void press(Element layer, PointerEvent pointer) {
        colour = Board.colour();
        points = new StringBuilder();
        count = 0;
        last = null;
        line = Board.createLine(colour);
        layer.appendChild(line);
        draw(pointer);
    }

    @Override
    public void move(PointerEvent pointer) {
        draw(pointer);
    }

    @Override
    public void release() {
        queue.add(line, points.toString(), colour);
    }

    private void draw(PointerEvent pointer) {
        var point = Board.locate(pointer);
        if (point == null) {
            drag.stop();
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
            drag.stop();
        }
    }
}
