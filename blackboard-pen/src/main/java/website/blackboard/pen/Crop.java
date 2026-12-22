package website.blackboard.pen;

import org.teavm.jso.dom.events.Event;
import org.teavm.jso.dom.html.HTMLInputElement;
import org.teavm.jso.dom.xml.Element;
import website.blackboard.pen.CropView.Edge;

/**
 * Marks the part of a photo to import.
 *
 * <p>The page's sliders hold the area, and are sent with the photo. Dragging a corner moves two of
 * them. The site does the cropping.
 */
final class Crop implements Drag.Handler {
    private static final String CAMERA = "camera";
    private static final String EXISTING = "photo";

    /** The smallest area each way, in steps: 5% of the photo. The site refuses less. */
    private static final int LEAST = 10;

    private final Drag drag = new Drag(this);

    private Edge across = Edge.LEFT;
    private Edge down = Edge.TOP;
    private double offsetAcross;
    private double offsetDown;

    /** Starts listening, and shows a photo that was chosen before now. */
    void listen() {
        var document = Board.document();
        document.addEventListener("change", this::choose);
        document.addEventListener("input", this::slide);
        drag.listen();
        for (var id : new String[] {CAMERA, EXISTING}) {
            var field = CropView.field(id);
            if (field != null && field.getFiles().getLength() > 0) {
                show(field);
            }
        }
    }

    @Override
    public boolean accepts(Element target) {
        return target.hasAttribute("data-corner");
    }

    @Override
    public void press(Element target, PointerEvent pointer) {
        var corner = target.getAttribute("data-corner");
        across = corner.endsWith("left") ? Edge.LEFT : Edge.RIGHT;
        down = corner.startsWith("top") ? Edge.TOP : Edge.BOTTOM;

        // A corner is rarely pressed exactly in the middle, and must not jump when it is.
        var position = Position.of(pointer, CropView.photo());
        offsetAcross = across.get() - position.x() * CropView.END;
        offsetDown = down.get() - position.y() * CropView.END;
    }

    @Override
    public void move(PointerEvent pointer) {
        var photo = CropView.photo();
        if (photo == null) {
            drag.stop();
            return;
        }
        var position = Position.of(pointer, photo);
        put(across, (int) Math.round(position.x() * CropView.END + offsetAcross));
        put(down, (int) Math.round(position.y() * CropView.END + offsetDown));
        CropView.drawArea();
    }

    @Override
    public void release() {
        // The sliders already hold the area.
    }

    private void choose(Event event) {
        var id = ((Element) event.getTarget()).getAttribute("id");
        if (CAMERA.equals(id) || EXISTING.equals(id)) {
            show(CropView.field(id));
        }
    }

    private void slide(Event event) {
        var id = ((Element) event.getTarget()).getAttribute("id");
        for (var edge : Edge.values()) {
            if (edge.isSlider(id)) {
                put(edge, edge.get());
                CropView.drawArea();
            }
        }
    }

    private static void show(HTMLInputElement field) {
        CropView.reset();
        var files = field.getFiles();
        if (files.getLength() > 0) {
            var other = CAMERA.equals(field.getId()) ? EXISTING : CAMERA;
            CropView.field(other).setValue("");
            CropView.show(files.get(0));
        }
    }

    /** Moves an edge as far as the opposite one and the photo allow. */
    private static void put(Edge edge, int steps) {
        int least =
                switch (edge) {
                    case LEFT, TOP -> 0;
                    case RIGHT -> Edge.LEFT.get() + LEAST;
                    case BOTTOM -> Edge.TOP.get() + LEAST;
                };
        int most =
                switch (edge) {
                    case LEFT -> Edge.RIGHT.get() - LEAST;
                    case TOP -> Edge.BOTTOM.get() - LEAST;
                    case RIGHT, BOTTOM -> CropView.END;
                };
        edge.set(Math.clamp(steps, least, most));
    }
}
